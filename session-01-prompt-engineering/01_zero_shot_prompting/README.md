# Zero-Shot Prompting

## Webpage Summarizer using ASD-STE100-style English

This notebook compares two actual model responses for the same validated webpage:

1. Generic prompt: **Summarize this article.**
2. Structured zero-shot prompt requesting **ASD-STE100-style English**.

The second prompt includes short-sentence, active-voice, consistent-terminology and fact-preservation
rules from the course document. Its output is style-inspired; formal ASD-STE100 compliance still
requires verification against the specification and vocabulary.

Open `01_zero_shot_webpage_summarizer.ipynb` directly in VS Code or your notebook editor. No other POC needs to run first.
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

## Choose and inspect the webpage

- Use a specific technical article, such as `https://docs.python.org/3/library/urllib.error.html`.
- Your existing `PAGE_URL` and `LIVE` settings are preserved. A homepage such as CNN aggregates
  many articles, so it is less suitable than one technical article for this exercise.
- `PAGE_URL = ''` selects the embedded fictional API rate-limit page explicitly.
- If a website needs JavaScript or blocks downloads, paste its visible article into
  `PASTED_ARTICLE_TEXT`. Pasted text takes precedence over URL downloading.
- The extractor reads complete HTML up to 12 MB, selects article/main/body text and detects the
  actual title. It does not silently summarize a truncated HTML prefix.
- Inspect the source preview, word count and character count. Title-only or very short sources
  stop the demonstration before a model call. The 80-word minimum is a classroom heuristic.
- Source text above 60,000 characters is rejected rather than silently cut. The preview alone is
  limited to 5,000 characters; both model blocks receive the same full validated source text.
- A green execution check means Python finished successfully. It does not verify extraction quality.

If your editor already has the notebook open, close/reopen it or reload its file from disk to see
the updated cells, then restart its kernel and run top to bottom. Install BeautifulSoup in that
kernel if needed: `%pip install beautifulsoup4`. Updating the notebook does not modify your `.env`.
