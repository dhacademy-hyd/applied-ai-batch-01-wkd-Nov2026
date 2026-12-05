# AI Newsletter Generator

Generate a newsletter from four articles and follow three LangChain workflow patterns in the browser. Each API run has one request ID shared by the activity panel and the FastAPI terminal.

| Run | Frontend connection | Backend mode |
| --- | --- | --- |
| Classroom replay | **Mock replay** | No backend required |
| End-to-end demo | **Live API** | `demo` with local fixtures, no API key required |
| Live articles and model | **Live API** | `openrouter` with public article URLs |

## Start the demo

Run the frontend in one terminal. Use Node.js 22.12+ or a later supported Node version. Use the Local URL printed by Vite.

```powershell
cd frontend
npm install
npm run dev
```

The frontend opens in **Mock replay** with the sample URLs filled in. Click **Generate Newsletter** to replay one revision and approval without starting FastAPI.

For the end-to-end demo, start FastAPI in a second terminal from the project root. Use Python 3.11+.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn newsletter.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

With FastAPI running, select **Live API**, click **Load demo URLs**, then click **Generate Newsletter**. The first draft describes a planned pilot as already underway. The evaluator asks for a correction, checks the revised draft against the fixture, and approves it. The four source links open the fixture articles.

## Use OpenRouter

Set `NEWSLETTER_MODE=openrouter` and `OPENROUTER_API_KEY` in `backend/.env`. Use `OPENROUTER_SUMMARIZER_MODEL`, `OPENROUTER_WRITER_MODEL`, and `OPENROUTER_EVALUATOR_MODEL` to demonstrate separate models. `OPENROUTER_MODEL` is the shared fallback. See the [backend configuration guide](backend/README.md#openrouter-mode) for a working three-model configuration. Restart FastAPI, select **Live API**, and enter four public HTML article URLs.

## Find the workflow patterns

| Pattern | File and function | What students can see |
| --- | --- | --- |
| Parallelization | [`backend/newsletter/workflow.py`](backend/newsletter/workflow.py) · `summarize_articles()` | `RunnableLambda(summarize_one).abatch(..., config={"max_concurrency": 4})` starts four independent uses of the same summary chain. Each invocation traces its own completion, while batch results stay in A1–A4 order. |
| Prompt chaining | [`backend/newsletter/chains.py`](backend/newsletter/chains.py) · `build_chains()` and [`backend/newsletter/workflow.py`](backend/newsletter/workflow.py) · `generate_newsletter()` | LCEL composes prompt templates, model calls, and output parsers. The workflow awaits the summaries, then passes them to the separate writer chain. |
| Evaluator–optimizer | [`backend/newsletter/workflow.py`](backend/newsletter/workflow.py) · `write_and_review()` | The evaluator receives the current draft and extracted sources. The next writer call receives the previous draft, summaries, issues, and selected source excerpts. The loop allows two revisions and releases only a draft that passes. |

During the demo, identify all four `summary` starts before the first finish, the A2 → A4 → A1 → A3 finish order, the writer starting after the last finish, then evaluator attempt 1 requesting changes and attempt 2 passing. The event log should end with the API approval followed by the UI render event. Match a request ID in the UI with the JSON lines in the FastAPI terminal.

See the [frontend setup and API contract](frontend/README.md) and the [backend setup and verification commands](backend/README.md). The `frontend/` folder is a standalone Vite project for participants.
