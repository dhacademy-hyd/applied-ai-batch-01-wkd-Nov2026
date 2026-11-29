# Content Generation with FastMCP and FastAPI

Build one MCP server with three content-generation tools, then consume those tools from a FastAPI web application and a separate command-line client. OpenRouter supplies the language model.

This project continues the earlier FastAPI article-generation exercise. The OpenRouter call now lives behind MCP tools. FastAPI becomes a consumer of those tools rather than calling the provider directly.

## What you will learn

- Define tools with FastMCP, type hints, descriptions, and structured results.
- Discover available tools and their input schemas through MCP.
- Call an MCP server from a FastAPI endpoint.
- Reuse the same MCP tools from a second client.
- Preserve useful provider errors across the OpenRouter, MCP, and REST layers.
- Render Markdown as safe HTML for a browser.

## Architecture and the reason for MCP

```text
Browser or Swagger UI
        |
        v
FastAPI web application        Command-line client
contains an MCP client         contains an MCP client
        |                              |
        +--------- MCP over HTTP ------+
                         |
                         v
               FastMCP server
               - generate_article
               - generate_newsletter
               - generate_top10_qa
                         |
                         v
              OpenRouter Chat Completions API
                         |
                         v
                Your selected language model
```

**FastAPI chooses which tool to call in ordinary Python code.** There is no agent, automatic tool selection, or extra routing model in this project. MCP defines discovery and execution; the application decides how to use them. Only the MCP server's provider module calls OpenRouter.

You could implement three ordinary Python functions or REST endpoints instead. MCP is used here to teach a common, discoverable interface that multiple clients can consume. The command-line demonstration makes that reuse visible. This is a general MCP server built with FastMCP, not an interactive MCP Apps extension.

## Requirements

- Python 3.11 to 3.14. Tested with Python 3.13 on Windows.
- Two terminal windows, both opened in this project folder.
- Internet access to install packages and call OpenRouter.
- An OpenRouter API key and the exact ID of an available text/chat model. You can reuse the model ID that worked in your earlier exercise.

Generation can incur model charges. Discovery, opening the form, rendering Markdown, and the automated tests do not call OpenRouter. A learning pack makes **three** generation calls. The newsletter is an educational digest about a topic; this application does not search for current news.

## Setup on Windows PowerShell

### 1 Open the project folder

```powershell
Set-Location 'D:\Dawood\GenAI Training\Batch-01-WKD-Nov2026\MCP Application'
```

If you downloaded the ZIP, extract it first and use your extracted folder instead.

### 2 Create and activate a virtual environment

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Use a supported Python version. On machines with several versions, `py -3.13 -m venv .venv` explicitly selects Python 3.13. A `.venv` already created on the trainer's computer can be used there; participants should create their own environments after copying the source.

If PowerShell blocks activation, you can avoid changing execution policy entirely. Replace `python` in the remaining commands with `.\.venv\Scripts\python.exe`.

### 3 Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

`requirements.txt` pins the direct dependencies. `requirements-lock.txt` records the complete tested dependency set; use `python -m pip install -r requirements-lock.txt` when reproducing the trainer's full environment.

### 4 Configure OpenRouter

```powershell
Copy-Item .env.example .env
notepad .env
```

Run the copy command only if you have not configured `.env` already. Enter your own values:

```dotenv
OPENROUTER_API_KEY=your-real-openrouter-key
OPENROUTER_MODEL=your-exact-model-id
```

Use a model ID from OpenRouter's model page, not its display name. Keep the other defaults for the first run. No key or model is bundled. Never include `.env` when sharing your project. The application loads `.env` relative to the project folder, and existing environment variables take precedence.

Configuration changes require restarting the MCP server. Restart FastAPI too if you change the MCP URL or client timeout. Free models may return 429 even on the first request when their provider has no available capacity.

### 5 Start the MCP server in Terminal 1

```powershell
python -m content_mcp.server
```

Leave this terminal running. The MCP endpoint is `http://127.0.0.1:8001/mcp`.

The MCP URL is a protocol endpoint, not an article webpage. Opening it in a browser address bar is not a valid test of tool execution. Use the client or `/api/tools` below.

### 6 Start FastAPI in Terminal 2

Open another PowerShell window, enter the same project folder, and activate the same environment:

```powershell
Set-Location 'D:\Dawood\GenAI Training\Batch-01-WKD-Nov2026\MCP Application'
.\.venv\Scripts\Activate.ps1
python -m uvicorn web_app.main:app --reload --host 127.0.0.1 --port 8000
```

Leave this terminal running too. If you skipped activation, use `.\.venv\Scripts\python.exe -m uvicorn ...`.

### 7 Open the application

- Browser form: <http://127.0.0.1:8000/>
- Swagger UI: <http://127.0.0.1:8000/docs>
- MCP tool discovery: <http://127.0.0.1:8000/api/tools>
- Familiar article URL: <http://127.0.0.1:8000/generate-article/database%20indexing%20strategy>

Start with discovery, which works even before you configure an OpenRouter key. Then enter `Database indexing strategy`, select an output, and generate it. The complete learning pack runs the tools sequentially and can take several minutes.

Use Ctrl+C in each terminal to stop its service. These commands bind to localhost for a classroom exercise. Add authentication and deployment controls before exposing either service beyond your machine.

## Optional setup on macOS or Linux

From the extracted project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
# Edit .env, then run these in separate activated terminals:
python -m content_mcp.server
python -m uvicorn web_app.main:app --reload --host 127.0.0.1 --port 8000
```

Windows is the verified environment; these are equivalent setup commands for other platforms.

## Tools and outputs

| MCP tool | Input | Output |
| --- | --- | --- |
| `generate_article` | `title` | Markdown article |
| `generate_newsletter` | `title` | Topic newsletter in Markdown |
| `generate_top10_qa` | `title` | Exactly ten question/answer objects plus a Markdown version |

Each tool returns `title`, `kind`, `content`, `questions`, `model`, and `usage`. The `questions` field is null for article and newsletter responses. Titles must contain 1 to 200 characters after trimming whitespace.

The Q&A tool requests JSON in its prompt and validates the response locally, including the count and distinct questions. It does not rely on provider-specific JSON-schema support. An invalid result is reported as an error rather than silently accepted or automatically regenerated.

## REST endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Browser form |
| GET | `/health` | Check the FastAPI process only |
| GET | `/api/tools` | Discover the MCP tools without a model call |
| POST | `/api/generate/article` | Generate an article |
| POST | `/api/generate/newsletter` | Generate a newsletter |
| POST | `/api/generate/qa` | Generate ten Q&A pairs |
| POST | `/api/learning-pack` | Call all three tools |
| GET | `/generate-article/{title}` | Render an article as HTML |
| POST | `/render` | Sanitize and render Markdown for the browser without a model call |

All generation POST requests accept a JSON body:

```json
{"title": "Database indexing strategy"}
```

For example, from a third activated PowerShell terminal:

```powershell
$body = @{ title = 'Database indexing strategy' } | ConvertTo-Json
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/generate/article' -Method Post -ContentType 'application/json' -Body $body
```

Swagger UI provides the same operation without writing a command. The path-style article URL uses `/generate-article/<title>`, not `/generate-article?title=...`.

## Demonstrate the second MCP client

With the MCP server running, execute in a third activated terminal:

```powershell
# Discovery only: no model charge, and FastAPI need not be running.
python client_demo.py

# One tool execution: this makes a model call.
python client_demo.py --kind newsletter --title 'Database indexing strategy'
```

The script prints names, descriptions, and input schemas, then optionally calls a selected tool. This demonstrates that the same server serves two independent consumers.

## Code tour

```text
content_mcp/
  config.py       Absolute .env loading and settings
  models.py       Shared request and response schemas
  errors.py       Serializable generation error
  openrouter.py   HTTP request, response checks, and provider error details
  generation.py   Prompts and ten-item Q&A validation
  server.py       Three FastMCP tool definitions and HTTP server entry point
web_app/
  gateway.py      MCP client and error translation
  main.py         FastAPI routes and Markdown sanitization
  templates/      Browser form and article page
  static/         Local stylesheet
client_demo.py    Another MCP client, independent of the web server
tests/           Provider tests and FastAPI-to-MCP workflow checks
docs/            Word training handout
README.md        Setup and demonstration guide
VALIDATION.md    Recorded checks and their scope
```

Read the files in this order during class: `models.py`, `server.py`, `generation.py`, `openrouter.py`, `gateway.py`, and `main.py`. First explain the capability, then follow a request through its implementation.

Tools are implemented in the starter project. Resources and prompts are explained in the Word handout as additional MCP primitives; they are not automatically exposed by the three tool definitions.

## Errors and troubleshooting

Failures return an HTTP error with a JSON `detail` object. The browser displays that explanation instead of hiding it behind a generic message. A rate-limit example is:

```json
{
  "detail": {
    "code": "openrouter_error",
    "message": "OpenRouter HTTP 429 (Too Many Requests): Provider returned error ...",
    "upstream_status": 429,
    "retry_after": "30"
  }
}
```

The exact message and optional retry hint depend on the provider. The configured API key is redacted from provider messages. Avoid sharing raw logs or unreviewed provider responses publicly.

| Symptom | What to check |
| --- | --- |
| `/health` works but `/api/tools` fails | MCP server running, correct URL and port; health checks only the web process |
| HTTP 503 with `configuration_error` | Fill in the key and model in `.env`, then restart the MCP server |
| `upstream_status` 401 | API key is missing, invalid, or disabled |
| `upstream_status` 402 | Account credit or spending limit; inspect the provider explanation |
| `upstream_status` 429 | Account limit or provider capacity; wait for the supplied retry hint or select another model |
| HTTP 504 with `provider_timeout` | Slow provider; retry or adjust timeout settings |
| `output_truncated` | Raise the output token budget or request less text; larger budgets may cost more |
| `invalid_qa_response` | Model output failed ten-item JSON validation; retry or use another text/chat model |
| Address already in use | Stop the earlier demo or choose another port |
| Markdown symbols in JSON | Expected API data; use the browser form or article page to see rendered HTML |
| Changes to `.env` have no effect | Restart the MCP process; existing shell environment variables override `.env` |

REST status mapping: invalid input is 422; provider rate limiting, configuration issues, and connectivity issues are 503; provider timeouts are 504; other generation/provider output failures are 502. `upstream_status` preserves the original provider status when available. The MCP client timeout is a separate limit and may produce a 503 communication error; keep it greater than the provider timeout.

The application intentionally makes no automatic provider retries. This prevents a single click from silently making several paid generation attempts. If a learning pack fails on its second or third item, earlier calls may already have incurred charges; the endpoint fails without a partial pack and restarting it repeats the earlier calls.

To change ports, update `MCP_SERVER_PORT` and `MCP_SERVER_URL` together in `.env`, restart both services, and change FastAPI's `--port` argument if necessary.

## Verify without spending model credits

```powershell
python -m pytest
```

The tests replace the OpenRouter HTTP transport with `httpx.MockTransport` and use a dummy key/model. They exercise actual FastMCP discovery and tool calls in memory, including FastAPI-to-MCP generation, Q&A count validation, error propagation, title validation, and safe HTML rendering. They make no requests to OpenRouter.

To run the optional local HTTP smoke check, use `python -m tests.http_smoke`. It creates and stops temporary localhost servers and still uses a mocked provider. The check recorded in `VALIDATION.md` verifies real MCP-over-HTTP communication separately. Mocked provider responses verify our code paths, not the availability or output quality of your selected live model.

## Suggested classroom sequence

1. Recall the original FastAPI-to-OpenRouter article generator.
2. Explain where model invocation and MCP tool invocation differ.
3. Start the MCP server and discover tools with `client_demo.py`.
4. Follow one article request through FastAPI, MCP, and OpenRouter.
5. Generate a newsletter and ten Q&A pairs for the same topic.
6. Stop only FastAPI and demonstrate the command-line client still works.
7. Run the tests, inspect an error response, and discuss provider-side 429 errors.
8. Use the assignment and interview questions in the Word handout.

## Official references

- [MCP introduction](https://modelcontextprotocol.io/docs/getting-started/intro)
- [MCP architecture](https://modelcontextprotocol.io/docs/learn/architecture)
- [FastMCP tools](https://gofastmcp.com/docs/servers/tools)
- [FastMCP client](https://gofastmcp.com/docs/clients/client)
- [Tool discovery and execution](https://gofastmcp.com/docs/clients/tools)
- [FastMCP HTTP deployment](https://gofastmcp.com/docs/deployment/http)
- [OpenRouter API](https://openrouter.ai/docs/api_reference/overview)
- [OpenRouter rate limits](https://openrouter.ai/docs/api_reference/limits)

Documentation checked on 29 November 2026. The project pins FastMCP 4.2.6; protocol lifecycle details differ across SDK/specification versions, so rely on the SDK rather than manually constructing handshake messages.
