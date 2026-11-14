# Independent Session 01 POCs

New to Python or VS Code? Follow the [Windows VS Code setup guide](VSCODE_SETUP.md) first.
It covers the Microsoft Python/Jupyter extensions, environments, notebook kernels and app launch commands.

Each numbered folder is a separate POC. There is no shared application code, shared configuration,
parent-folder import or dependency on another POC. Each folder provides `.env.example`, requirements
and instructions. Copy the template to a local `.env` and add your own key. The seven notebooks contain all their helper functions,
prompts and example data directly in their cells.

## Choose one POC

| Topic | Open this notebook or application | What to copy |
|---|---|---|
| 1 Zero-shot webpage summarization | [Notebook](01_zero_shot_prompting/01_zero_shot_webpage_summarizer.ipynb) | The notebook alone; `.env` is optional |
| 2 Few-shot invoice classification | [Notebook](02_few_shot_prompting/02_few_shot_invoice_classification.ipynb) | The notebook alone; `.env` is optional |
| 3 Reusable prompt templates | [Application](03_reusable_prompt_templates/app.py) | Only the `03_reusable_prompt_templates` folder |
| 4 Pydantic validation | [Notebook](04_pydantic_validation/04_pydantic_application_validation.ipynb) | The notebook alone; `.env` is optional |
| 5 Confidence and human review | [Application](05_confidence_human_review/app.py) | Only the `05_confidence_human_review` folder |
| 6 Prompt caching | [Notebook](06_prompt_caching/06_prompt_caching.ipynb) | The notebook alone; `.env` is optional |
| 7 Document prompt injection | [Notebook](07_document_prompt_injection/07_document_prompt_injection.ipynb) | The notebook alone; `.env` is optional |
| 8 Local invoice processing lab | [Application](08_invoice_processing_lab/app.py) | Only the `08_invoice_processing_lab` folder |
| 9 Chain-of-thought prompting | [Notebook](09_chain_of_thought_prompting/09_chain_of_thought_prompting.ipynb) | The notebook alone; `.env` is optional |
| 10 Direct user-prompt injection | [Notebook](10_user_prompt_injection/10_user_prompt_injection.ipynb) | The notebook alone; `.env` is optional |


## Teach with any notebook independently

1. Open one `.ipynb` directly in VS Code or your notebook editor. JupyterLab is optional.
2. Select your prepared Python `.venv` kernel. Python 3.11+ is supported; the workspace environment
   already has Python 3.12 and the required packages. You do not need to recreate it.
3. Run the cells top to bottom. You can paste those cells into a new notebook in an empty directory.
   All sample text and custom functions are included. No sample PDF, HTML file, Python module,
   neighboring notebook or parent directory is needed.
4. Keep `LIVE = False` to rehearse offline. For live calls, fill in that POC's `.env`, set `LIVE = True`
   in the setup cell and rerun it before running the following cells.

The notebook reads `.env` from the kernel working directory and prints the exact path it checks.
If your editor starts the kernel elsewhere, set `ENV_PATH` in the setup cell to the `.env` you want.
When copying cells into a new notebook, you can create a `.env` beside it, change `ENV_PATH`, or
let live mode prompt privately for the key and model. No real credential is included in these files.

Each notebook lists its pip dependencies in a commented installation cell, and its POC folder also
contains `requirements.txt`. Third-party Python packages are the only external code dependencies.

## Configure each POC separately

Each POC provides `.env.example`. Create your ignored local `.env` before using live mode:

```text
OPENROUTER_API_KEY=
OPENROUTER_MODEL=
OPENROUTER_RESPONSE_FORMAT=json_schema
```

Put your OpenRouter key and exact model ID into the `.env` belonging to the POC you want to use.
Copy the same key into multiple POC `.env` files if you want to use it for several demonstrations.
No POC reads another POC's `.env`. For the apps, choose an endpoint supporting the selected output
format, or explicitly choose `json_object` or `prompt_only`. Application validation remains active
in every mode. Invoice validation/injection notebooks have their own `OUTPUT_MODE` cell.

## Run one application independently

With the prepared workspace environment active, navigate to just the app's folder:

```powershell
# Example: from session_01_materials
cd .\05_confidence_human_review
python -m streamlit run app.py --server.address 127.0.0.1
```

Each app's own `README.md` has its launch command. Each folder contains its own `app.py`, `.env`,
`requirements.txt`, `launch.ps1`, `.streamlit` settings, six fictional PDFs, simulated offline
responses and local tests. All custom Python functions are in that app's `app.py`.
Copy only that app folder to another machine; install its requirements and run it there.
No shared launcher or common module is required. An existing Python environment can be reused
for the standard packages; a fresh machine can create a local environment for the chosen POC.

The apps always read `.env` next to their own `app.py`, regardless of the terminal's working directory.
They store results in their own ignored `output/` directory. No saved classroom review queue is distributed.

## Confidence demo

In POC 5, select `02_modelmeter_low_confidence.pdf` in Offline demo mode. The simulated response
has total 12500 with model confidence 0.61; the PDF total is 11800. At threshold 0.85 the field is
orange. Enter your reviewer name, click **Review**, correct the value to `11800` in the popup and
save it. The field becomes **Human reviewed**, retaining its original model score. A separate
**Approve invoice** action records the human decision. High-confidence fields appear green and
remain pending invoice approval.

POC 8 extends that workflow with multiple-PDF uploads, duplicate checks and Excel review export.
It also supports `python app.py --batch --demo` without opening the UI.

## Verification

The original five notebooks were copied individually into otherwise empty temporary directories and every
code cell was executed offline. Their own API helpers were also exercised using mocked responses.
All three application folders were copied separately and tested with their own tests, including
local offline extraction and, where applicable, popup correction, explicit approval and Excel export.
No real OpenRouter calls were made; add your key/model to test live behavior.

The two additional notebooks were also copied individually into empty temporary directories and executed
offline. Their live-mode comparisons and optional evaluation loops passed checks using mocked responses.
The reasoning notebook checks final answers against Decimal arithmetic and does not assume improved
accuracy. The direct-injection notebook compares message boundaries and keeps approval in application code.

Run an application's local checks from its folder with:

```powershell
python -m unittest discover -s tests -v
```

## Classroom limits

- ASD-STE100-style summaries are writing exercises, not formal compliance verification.
- Prompt cache metrics are measured only in live mode. Missing metrics are unknown, not assumed
  cache hits. Provider support, eligible length, routing and expiry can affect reuse.
- Self-reported confidence is uncalibrated. Inspect source values before approving records.
- The apps support text-based PDFs, not OCR, and use simple subtotal-plus-tax arithmetic. Reviewers
  are self-declared; this is a local single-user classroom POC, not an authenticated finance system.
- All supplied invoices are fictional. Use fictional or authorized redacted inputs for live calls.

## References

- [OpenRouter API](https://openrouter.ai/docs/api-reference/overview)
- [Structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs)
- [Prompt caching](https://openrouter.ai/docs/guides/best-practices/prompt-caching)
- [Pydantic models](https://docs.pydantic.dev/latest/concepts/models/)
- [Streamlit dialogs](https://docs.streamlit.io/develop/api-reference/execution-flow/st.dialog)
- [ASD-STE100](https://www.asd-ste100.org/)
