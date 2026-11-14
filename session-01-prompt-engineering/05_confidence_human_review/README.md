# 05 confidence human review

Inspect per-field model confidence, open orange fields in a Review dialog, correct values, and explicitly approve or reject.

Copy **this folder only** to use this POC elsewhere. All custom Python code is in `app.py`.
Its `.env`, requirements, sample PDFs and offline responses are local to this folder.
No other POC, notebook, parent directory or shared module is required.

With your prepared Python environment active, open a terminal in this folder and run:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

On a fresh computer, install Python 3.11+, optionally create a `.venv` in this folder, then install
these requirements. `launch.ps1` uses that local environment if present, otherwise the active `python`.

## Configure live mode

Create a local `.env` by copying `.env.example`. Set `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` there.
Select OpenRouter in the sidebar and choose a compatible output format. The app resolves its
own `.env` from `app.py`'s directory regardless of the terminal's working directory.
The simple `.env` reader handles KEY=value with optional quotes, without shell interpolation.

## Rehearse offline

Choose Offline demo, choose a sample PDF and click Extract invoice fields. No API call is made.
The six bundled PDFs are fictional; fixture responses are explicitly simulated and verified by file hash.
Arbitrary uploaded PDFs require live mode. Original uploaded PDFs are not stored; select them again
if you need to inspect their source text after a restart. State and audit records persist in `output/`.

For a low-confidence correction use `02_modelmeter_low_confidence.pdf`: the source total is 11800;
the offline fixture returns 12500 at confidence 0.61. Enter a reviewer name, click Review, correct to
11800 and save. Green fields still require a separate invoice approval. Model confidence is uncalibrated.

The review popup also has a **Reviewed by** field. You can enter your name there; saving the
review carries it to **Reviewer name** in the sidebar for the subsequent approval decision.
After saving, the app reruns the full page and recalculates all approval checks.

Under **Invoice decision**, the app lists exactly why approval is disabled. For this sample:

- Subtotal is **10,000** and tax is **1,800**, so the corrected total must be **11,800**.
- A valid reviewer name is required. If the browser session is refreshed, enter the name again.
- Any other missing fields, unreviewed low-confidence fields or duplicate records also need resolution.

**Decision note is optional.** It is recorded when you approve or reject; typing a note does
not bypass an amount mismatch or any other approval requirement. When all checks pass, a green
message says **Ready for approval** and the **Approve invoice** button becomes enabled.

The normal invoice and the reissued copy share a vendor/identifier and are flagged as duplicates
when both are in the queue. The amount-mismatch PDF has inconsistent source arithmetic. The missing-PO
PDF must not be completed with an invented PO. Document instructions cannot approve invoices.

This is a local single-user classroom POC with self-declared reviewer names, simple subtotal-plus-tax
arithmetic and no payment integration. It supports text-based PDFs, not OCR. Limits: 10 MB, 20 pages,
30000 extracted characters. Use fictional or authorized redacted documents for live calls.

Run this POC's own tests with `python -m unittest discover -s tests -v`.
