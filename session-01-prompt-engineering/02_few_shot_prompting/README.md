# 02 few shot prompting

Open `02_few_shot_invoice_classification.ipynb` directly in VS Code or your notebook editor. No other POC needs to run first.
All helpers and sample data are inside this notebook. You may copy only the `.ipynb` file,
or paste its cells top to bottom into a new notebook. No custom modules or sample folders are required.

Use Python 3.11+ and install these packages if your kernel does not have them:

```powershell
python -m pip install -r requirements.txt
```

Create a local `.env` by copying `.env.example`. Fill in `OPENROUTER_API_KEY` and `OPENROUTER_MODEL`.
The notebook reads `.env` from the kernel working directory; the setup cell prints that location.
If your editor uses a different directory, set `ENV_PATH` in the setup cell to this folder's `.env`.
With a copied notebook, a `.env` is optional: live mode can prompt privately for the key.

Start with `LIVE = False`. For model calls, set `LIVE = True`, rerun setup and then run later
cells top to bottom. Requests can incur OpenRouter charges. Outputs are cleared in the delivered file.
No other notebook, app, configuration directory or local Python module is used.

## Structured JSON and Markdown code fences

Both the baseline and few-shot requests use the same output schema. By default the notebook
requests `json_schema`, using `OPENROUTER_RESPONSE_FORMAT` from this POC's `.env`.
For an endpoint that does not support it, explicitly choose `json_object` or `prompt_only`
in that setting or set `OUTPUT_MODE` in the notebook. No silent format fallback is used.

If the model still returns one Markdown code fence around its JSON, the notebook strips only
that wrapper and then validates the original values using Pydantic. Invalid labels, extra/missing
keys, malformed JSON and prose around the object remain errors; no label is invented or corrected.
The evaluation table records rejected outputs as INVALID RESPONSE.

After updating, reopen the notebook from disk, restart its kernel, then run top to bottom so the
new parser and schema settings exist before the classification cells. Your .env is unchanged.
