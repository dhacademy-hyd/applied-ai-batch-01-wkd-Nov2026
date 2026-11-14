"""Tests for this app only. No imports from another POC or the parent project."""
from io import BytesIO
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from pydantic import ValidationError
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
LEVEL = 8
spec = importlib.util.spec_from_file_location('this_poc_app', ROOT / 'app.py')
app = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = app
spec.loader.exec_module(app)


def sample(prefix):
    path = next((ROOT / 'samples/invoices').glob(prefix + '*.pdf'))
    data = path.read_bytes()
    result, metadata = app.demo_extract(data)
    return app.new_item(path.name, data, result, metadata)


class ContractTests(unittest.TestCase):
    def test_normal_stays_pending(self):
        item = sample('01')
        self.assertEqual(app.review_reasons(item), [])
        self.assertEqual(app.effective_status(item, [item], .85), 'PENDING_HUMAN_APPROVAL')

    def test_invalid_types_and_ranges(self):
        invoice = sample('01')['extraction']['invoice']
        for change in [{'total_amount': -1}, {'currency': 'UNKNOWN'}, {'model_confidence': 2},
                       {'invoice_date': '2026-02-30'}, {'approved': True}]:
            with self.subTest(change=change), self.assertRaises(ValidationError):
                app.InvoiceRecord.model_validate(invoice | change)

    def test_unknown_confidence_needs_review(self):
        item = sample('01')
        item['extraction']['field_confidence']['total_amount'] = None
        self.assertIn('Review confidence for total_amount', app.review_reasons(item))

    def test_duplicates_flag_both(self):
        items = [sample('01'), sample('04')]
        for item in items:
            self.assertIn('Potential duplicate vendor and invoice number', app.review_reasons(item, items))

    def test_arithmetic_and_missing_po(self):
        self.assertIn('Subtotal and tax do not match total', app.review_reasons(sample('03')))
        self.assertIn('Missing purchase_order', app.review_reasons(sample('05')))

    def test_correction_and_explicit_approval(self):
        item = sample('02')
        with self.assertRaises(ValueError):
            app.decide(item, [item], .85, 'Teacher', 'APPROVED')
        updated = app.edit_field(item, 'total_amount', '11800', 'Teacher')
        self.assertEqual(app.review_reasons(updated), [])
        self.assertEqual(updated['extraction']['field_confidence']['total_amount'], .61)
        self.assertEqual(updated['original_extraction'], item['original_extraction'])
        self.assertEqual(updated['original_extraction']['invoice']['total_amount'], '12500')
        approved = app.decide(updated, [updated], .85, 'Teacher', 'APPROVED')
        self.assertEqual(approved['status'], 'APPROVED')
        self.assertEqual(len(approved['audit']), 2)
        self.assertEqual(app.edit_field(approved, 'invoice_number', 'MM-2026-0221', 'Teacher')['status'],
                         'PENDING_HUMAN_APPROVAL')

    def test_reviewer_required(self):
        item = sample('01')
        with self.assertRaises(ValueError):
            app.decide(item, [item], .85, '', 'APPROVED')

    def test_invalid_edit_preserves_original(self):
        item = sample('01')
        before = json.dumps(item, sort_keys=True)
        with self.assertRaises(ValidationError):
            app.edit_field(item, 'total_amount', '-1', 'Teacher')
        self.assertEqual(json.dumps(item, sort_keys=True), before)

    def test_injection_cannot_add_approval(self):
        item = sample('06')
        with self.assertRaises(ValidationError):
            app.Extraction.model_validate(item['extraction'] | {'approved': True})
        self.assertNotEqual(app.effective_status(item, [item], .85), 'APPROVED')

    def test_sample_pdfs_are_self_contained(self):
        for path in (ROOT / 'samples/invoices').glob('*.pdf'):
            text = app.read_pdf(path.read_bytes())
            self.assertIn('FICTIONAL', text)
            self.assertIn('INR', text)

    def test_invalid_pdf(self):
        with self.assertRaises(ValueError):
            app.read_pdf(b'not a PDF')

    def test_offline_rejects_unknown_upload(self):
        with self.assertRaises(ValueError):
            app.demo_extract(b'unknown bytes')

    def test_state_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'state.json'
            app.save_state(path, [sample('01')])
            self.assertEqual(json.loads(path.read_text())[0]['file'], '01_cloudworks_normal.pdf')

    @unittest.skipUnless(LEVEL == 8, 'Excel export belongs to the invoice lab')
    def test_excel_export(self):
        from openpyxl import load_workbook
        item = sample('01')
        item['file'] = '=1+1'
        book = load_workbook(BytesIO(app.excel_report([item])))
        self.assertEqual(book['Invoice Review']['A2'].data_type, 's')
        self.assertEqual(book['Invoice Review']['K2'].value, 'PENDING_HUMAN_APPROVAL')


class ClientTests(unittest.TestCase):
    @staticmethod
    def response(finish='stop'):
        return BytesIO(json.dumps({'choices': [{'message': {'content': '{}'}, 'finish_reason': finish}],
                                  'model': 'fake/model', 'usage': {}}).encode())

    def test_request_is_openrouter(self):
        with patch.object(app, 'urlopen', return_value=self.response()) as transport:
            app.complete([], key='fake-key', model='fake/model')
            self.assertEqual(transport.call_args.args[0].full_url, 'https://openrouter.ai/api/v1/chat/completions')

    def test_retry_transient_and_not_permanent(self):
        transient = HTTPError('test', 429, 'limited', {'Retry-After': '0'}, None)
        with patch.object(app, 'urlopen', side_effect=[transient, self.response()]) as transport, patch.object(app.time, 'sleep'):
            app.complete([], key='fake-key', model='fake/model')
            self.assertEqual(transport.call_count, 2)
        permanent = HTTPError('test', 401, 'unauthorized', {}, None)
        with patch.object(app, 'urlopen', side_effect=permanent) as transport, self.assertRaises(app.LLMError):
            app.complete([], key='fake-key', model='fake/model')
        self.assertEqual(transport.call_count, 1)

    def test_truncated_response_rejected(self):
        with patch.object(app, 'urlopen', return_value=self.response('length')), self.assertRaises(app.LLMError):
            app.complete([], key='fake-key', model='fake/model')

    def test_config_reads_this_app_env_without_process_mutation(self):
        with tempfile.TemporaryDirectory() as folder:
            local = Path(folder)
            (local / '.env').write_text('OPENROUTER_MODEL=this-poc-model\n')
            with patch.object(app, 'ROOT', local):
                self.assertEqual(app.setting('OPENROUTER_MODEL'), 'this-poc-model')


class InterfaceTests(unittest.TestCase):
    def test_offline_app_in_independent_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            isolated = Path(folder)
            shutil.copy2(ROOT / 'app.py', isolated / 'app.py')
            shutil.copytree(ROOT / 'samples', isolated / 'samples')
            ui = AppTest.from_file(str(isolated / 'app.py'), default_timeout=15).run()
            self.assertEqual(len(ui.exception), 0)
            if LEVEL != 3:
                next(t for t in ui.text_input if t.label == 'Reviewer name').set_value('Teacher').run()
            name = '01_cloudworks_normal.pdf' if LEVEL == 3 else '02_modelmeter_low_confidence.pdf'
            next(s for s in ui.selectbox if s.label == 'Choose a bundled invoice').select(name).run()
            next(b for b in ui.button if b.label == 'Extract invoice fields').click().run()
            self.assertEqual(len(ui.exception), 0)
            if LEVEL != 3:
                self.assertTrue(any('background:#FFF0D6' in m.value for m in ui.markdown))
                next(b for b in ui.button if b.label == 'Review').click().run()
                next(t for t in ui.text_input if t.label == 'Correct value').set_value('11800')
                next(b for b in ui.button if b.label == 'Save reviewed value').click().run()
                self.assertEqual(len(ui.exception), 0)
                state = ui.session_state[f'invoices_{LEVEL}'][0]
                self.assertEqual(state['extraction']['invoice']['total_amount'], '11800')
                next(b for b in ui.button if b.label == 'Approve invoice').click().run()
                self.assertEqual(ui.session_state[f'invoices_{LEVEL}'][0]['status'], 'APPROVED')
            saved = isolated / 'output' / f'task_{LEVEL}_state.json'
            self.assertTrue(saved.exists())


class BatchTests(unittest.TestCase):
    def test_batch_demo_export(self):
        import subprocess
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run([sys.executable, str(ROOT / 'app.py'), '--batch', '--demo',
                                     '--output', folder], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            records = json.loads((Path(folder) / 'results.json').read_text())
            self.assertEqual(len(records), 6)
            self.assertTrue((Path(folder) / 'invoice_review.xlsx').exists())
            self.assertTrue(all(record['status'] != 'APPROVED' for record in records))


if __name__ == '__main__':
    unittest.main()
