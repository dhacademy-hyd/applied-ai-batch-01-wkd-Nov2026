# AI Newsletter Generator · Instructor backend

Use Python 3.11 or later. From this directory, create a virtual environment and install the dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn newsletter.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

On macOS or Linux, use `python3`, `.venv/bin/python` and `cp .env.example .env`. Start `uvicorn` with the same arguments.

## Demo mode

`NEWSLETTER_MODE=demo` is the default. Set the frontend connection to **Live API** and use **Load demo URLs**. The backend maps each input to its local HTML fixture. The deterministic models run through the same prompt templates, LCEL chains, Pydantic parsers, workflow, and stream as OpenRouter mode. Each summary has a different delay. The writer's first draft deliberately confuses a planned bus pilot with a pilot already underway. The evaluator checks the revised text and returns a pass on the second attempt.

To observe just the stream from PowerShell, send this request with FastAPI running.

```powershell
$body = @{urls = @(
  'https://newsletter.example/articles/night-bus',
  'https://newsletter.example/articles/seed-library',
  'https://newsletter.example/articles/river-sensors',
  'https://newsletter.example/articles/repair-clinic'
)} | ConvertTo-Json -Compress
$body | curl.exe -N -sS -H 'Content-Type: application/json' --data-binary '@-' http://127.0.0.1:8000/api/newsletter
```

## OpenRouter mode

Set `NEWSLETTER_MODE=openrouter` and your existing `OPENROUTER_API_KEY` in `.env`. Set a model per stage and restart FastAPI after editing `.env`.

```dotenv
OPENROUTER_SUMMARIZER_MODEL=deepseek/deepseek-v4.1-flash
OPENROUTER_WRITER_MODEL=google/gemini-3.5-flash
OPENROUTER_EVALUATOR_MODEL=openai/gpt-5.4-mini
```

`OPENROUTER_MODEL` is the fallback for any stage with a blank or absent override. Set just the fallback to use one model throughout. All models use Chat Completions. Choose an evaluator with OpenRouter JSON Schema support and enough context to review the four source texts together. The browser shows the model ID as each stage starts. [OpenRouter structured output guidance](https://openrouter.ai/blog/tutorials/structured-output-llm/)

Use four publicly accessible HTML articles. The fetcher checks both literal addresses and the DNS answers it connects to, including across redirects. Each article has a 12-second deadline, up to four redirects, a 2 MB HTML download limit, and a 16,000-character extracted-text limit. Use readable pages with server-rendered paragraphs. An input error stops the run and identifies its A1–A4 position. The fetcher requests uncompressed HTML and reports an actionable error for unsupported encodings, blocked destinations, failed downloads and empty pages.

Set `FRONTEND_ORIGINS` to a comma-separated list of allowed frontend origins if you serve Vite somewhere other than the default port. Keep the API key in the backend environment. The FastAPI terminal writes per-run JSON trace metadata. Prompt text, source contents, newsletter text, model responses, and credentials stay out of those logs.

Each model call has a 60-second wall-clock limit. The evaluator asks OpenRouter for a JSON Schema response and validates the complete output with Pydantic. If the output is empty, truncated, invalid JSON, or fails the review schema, it retries once on the same draft. The retry leaves the draft attempt number unchanged. The workflow still allows at most two writer revisions. A successful first-pass run makes six model calls. A run that uses every revision and every review-format retry can make up to thirteen.

If a call fails, match the browser's request ID to the terminal's JSON trace. The event identifies the failed stage, selected model, draft attempt where applicable, failure code, and upstream HTTP status when available. A review-format retry gets a `retrying` event. Authentication, billing, rate limit, timeouts and provider errors have separate messages.

## Read the implementation

- `newsletter/api.py` streams NDJSON in `newsletter()` and `stream_events()`. `newsletter/trace.py` assigns the request ID and records matching metadata for every streamed backend event.
- `newsletter/openrouter_models.py` resolves the stage overrides inside `configured_model_ids()` and creates the three model clients inside `build_openrouter_chains()`.
- `newsletter/workflow.py` contains `summarize_articles()` for parallelization, `generate_newsletter()` for the summary-to-writer handoff, `write_and_review()` for the review loop and `evaluate_draft()` for the bounded format retry.
- `newsletter/chains.py` has the three prompt templates and `build_chains()` for LCEL composition. `newsletter/models.py` validates the writer and evaluator outputs.

Run the deterministic workflow regression checks after installing dependencies.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
