# AI Newsletter Generator · Frontend

Open the extracted `frontend` folder in VS Code. Use Node.js 22.12+ or a later supported Node version.

```sh
npm install
npm run dev
```

Open Vite's Local URL, usually `http://localhost:5173`. **Mock replay** is selected by default and the four demo URLs are prefilled. Click **Generate Newsletter** to see overlapping summary activity, a revision, and the approved edition. The four sample links open HTML files bundled under `public/demo-articles/`.

For **Live API**, start the FastAPI backend and select that connection in the toolbar. The default API URL is `http://127.0.0.1:8000`. Copy `.env.example` to `.env` to set `VITE_API_BASE_URL` or to start in live mode with `VITE_MODE=live`. Restart Vite after editing `.env`. When the backend runs with local fixtures, click **Load demo URLs**. When it runs with OpenRouter, enter four public article URLs. Set `FRONTEND_ORIGINS` on FastAPI if Vite runs on a different origin.

Use `npm run build` to produce a static build in `dist/`.

## Classroom API contract

The React client sends a `POST /api/newsletter` with `Content-Type: application/json` and `Accept: application/x-ndjson`. The four strings are in input order and map to A1, A2, A3, and A4.

```json
{
  "urls": [
    "https://newsletter.example/articles/night-bus",
    "https://newsletter.example/articles/seed-library",
    "https://newsletter.example/articles/river-sensors",
    "https://newsletter.example/articles/repair-clinic"
  ]
}
```

Return HTTP `200` and `Content-Type: application/x-ndjson`. Write and flush each complete JSON object followed by a newline as work happens. Use `Cache-Control: no-cache, no-transform` and disable buffering where applicable. For cross-origin requests, allow the Vite origin and the `POST` method. All events from one run share the backend-generated `request_id`. Every event includes `timestamp` (ISO 8601), `elapsed_ms` (milliseconds since API receipt), `stage`, `status`, and a user-facing `message`.

| Stage | Statuses | Extra fields |
| --- | --- | --- |
| `api` | `received` | `mode` (`demo`, `openrouter`, or `mock` in replay) |
| `fetch`, `summary` | `started`, `finished`, `failed` | `article_id`; optional `model` on summary events |
| `writer` | `started`, `finished`, `failed` | `attempt` (1 for the first draft, 2 and 3 for revisions); optional `model` |
| `evaluator` | `started`, `retrying`, `finished`, `failed` | `attempt`; optional `model`; on `finished`, also `verdict` (`pass` or `revise`) and `issues` |
| `api` | `approved` | `attempt`, `newsletter` |
| `api` | `failed` | `code`; optionally `failed_stage`, `article_id`, `attempt`, `model`, `model_attempt`, `upstream_status`, and `issues` |

The UI adds its own `ui/submitted` and `ui/rendered` entries using the same request ID. `src/stream.js` decodes streamed lines. `src/mock.js` yields objects with the same contract, and `src/main.jsx` handles both sources through the same submit and render path.

`attempt` identifies the draft. A `retrying` event means the evaluator is trying the same draft again after an invalid response. `model_attempt` can identify the first or second model call on that draft. `upstream_status` is the model provider's HTTP status when available.

### Progress and review

```ndjson
{"request_id":"run-123","timestamp":"2026-09-15T12:00:00.000Z","elapsed_ms":0,"stage":"api","status":"received","message":"FastAPI received the request","mode":"demo"}
{"request_id":"run-123","timestamp":"2026-09-15T12:00:00.550Z","elapsed_ms":550,"stage":"summary","status":"started","message":"Summarizing article","article_id":"A1"}
{"request_id":"run-123","timestamp":"2026-09-15T12:00:02.750Z","elapsed_ms":2750,"stage":"evaluator","status":"finished","message":"Revision requested","attempt":1,"verdict":"revise","issues":[{"detail":"Describe the bus pilot as planned and give its scheduled start date.","source_ids":["A1"]}]}
```

### Approval

The approved event follows a `pass` for the same attempt. The newsletter includes plain-text `headline`, `introduction`, and `sections`, each with at least one source ID. `sources` has exactly four absolute HTTP(S) links in A1–A4 order.

```ndjson
{"request_id":"run-123","timestamp":"2026-09-15T12:00:03.740Z","elapsed_ms":3740,"stage":"evaluator","status":"finished","message":"Approved","attempt":2,"verdict":"pass","issues":[]}
{"request_id":"run-123","timestamp":"2026-09-15T12:00:03.741Z","elapsed_ms":3741,"stage":"api","status":"approved","message":"API sent the approved newsletter","attempt":2,"newsletter":{"headline":"The Community Brief","introduction":"Four updates from around town.","sections":[{"heading":"Transit pilot","body":"Morrow Transit plans to start the pilot October 16.","source_ids":["A1"]},{"heading":"Seed library","body":"The seed library opened September 12.","source_ids":["A2"]},{"heading":"River sensors","body":"Researchers deployed three sensors.","source_ids":["A3"]},{"heading":"Repair clinic","body":"Volunteers repaired 31 items.","source_ids":["A4"]}],"sources":[{"id":"A1","title":"Late-night bus pilot","url":"http://127.0.0.1:8000/demo/articles/night-bus"},{"id":"A2","title":"Seed library opens","url":"http://127.0.0.1:8000/demo/articles/seed-library"},{"id":"A3","title":"Three river sensors deployed","url":"http://127.0.0.1:8000/demo/articles/river-sensors"},{"id":"A4","title":"September repair clinic","url":"http://127.0.0.1:8000/demo/articles/repair-clinic"}]}}
```

### Failure

End with one `api/failed` event and omit the newsletter payload. Include the source ID for an article failure and the issues for a review failure.

```ndjson
{"request_id":"run-456","timestamp":"2026-09-15T12:01:00.260Z","elapsed_ms":260,"stage":"api","status":"failed","message":"A2: Use a URL on the public internet.","article_id":"A2","code":"article_fetch_failed"}
{"request_id":"run-789","timestamp":"2026-09-15T12:02:21.770Z","elapsed_ms":21770,"stage":"api","status":"failed","message":"OpenRouter rate-limited the request. Wait briefly or choose another model for this stage.","code":"rate_limited","failed_stage":"evaluator","attempt":2,"model":"openai/gpt-5.4-mini","model_attempt":1,"upstream_status":429}
```
