# 07 document prompt injection

Open `07_document_prompt_injection.ipynb` directly in VS Code or your notebook editor. No other POC needs to run first.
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
