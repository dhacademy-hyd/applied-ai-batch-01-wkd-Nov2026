# Enterprise Search Copilot

A Windows teaching workspace for following an answer from ranked chunks to cited claims. The React studio, notebook and evaluation command call the same LangChain workflow. FastAPI combines BM25 with cosine search. The AWS lab uses private RDS PostgreSQL with pgvector. The laptop defaults to a local JSON vector file for offline practice. [AWS deployment, class startup and shutdown](AWS%20Classroom%20Deployment.md).

## Open the studio

For a first run, follow [Clean Windows installation](#clean-windows-installation) below. After setup, run these commands from the course repository root in PowerShell. Keep the terminal open.
This automatically starts indexing, the FastAPI backend and the React frontend.

```powershell
Set-Location 'Enterprise Search - RAG and AWS'
.\Start-Studio.ps1 -Provider openrouter
```

Open **http://127.0.0.1:5173**. Indexing, live queries and RAGAS evaluation use your OpenRouter credits.

### Clean Windows installation

Install **64-bit Python 3.11** via uv and **Node.js 22.12+** with npm. If needed, install uv and Node with the following commands, then reopen PowerShell.

```powershell
winget install --id astral-sh.uv -e
winget install --id OpenJS.NodeJS.LTS -e
```

Open PowerShell in the **Enterprise Search - RAG and AWS** folder. The following commands preserve an existing local configuration.

```powershell
uv venv --python 3.11 .venv
uv pip sync --python .\.venv\Scripts\python.exe .\backend\requirements.txt
if (!(Test-Path .\backend\.env)) { Copy-Item .\backend\.env.example .\backend\.env }
notepad .\backend\.env
```

Paste your [OpenRouter key](https://openrouter.ai/keys) after `OPENROUTER_API_KEY=` in `backend/.env`. Save the file and close the editor before continuing. Keep the template blank. Never put the key in the frontend.

```powershell
Push-Location frontend
npm.cmd ci
npm.cmd run build
Pop-Location
Push-Location backend
..\.venv\Scripts\python.exe -m copilot.importer --remote
Pop-Location
.\Start-Studio.ps1 -Provider openrouter
```

The backend lock pins direct and transitive packages for Windows x64/Python 3.11. The tested interpreter was 3.11.14. `requirements.in` records the direct dependencies. The frontend ships its own package lock and font assets. Set `VITE_API_BASE_URL` in `frontend/.env` for a different backend and allow the corresponding browser origin in `backend/.env`. Vite reads that value at startup or build time.

### OpenRouter settings

Open `backend/.env` in a local editor. Set `COPILOT_PROVIDER=openrouter`, fill in the existing line with `OPENROUTER_API_KEY=` followed by your own key and save. Chat, embeddings and evaluation have independent model settings. The verified catalog defaults are `openai/gpt-4o-mini` for chat and judge and `openai/text-embedding-3-small` for embeddings. The latter accepts text input up to 8,192 tokens. The chat model advertises JSON responses and temperature control. [Chat model](https://openrouter.ai/openai/gpt-4o-mini) · [Embedding API](https://openrouter.ai/docs/api/reference/embeddings) · [Embedding model catalog](https://openrouter.ai/api/v1/embeddings/models)

```powershell
notepad .\backend\.env
.\Start-Studio.ps1 -Provider openrouter
```

The key stays server-side. API responses contain claims and evidence. Request logs contain request IDs, retrieval/generation durations and chunk IDs. The notebook reads the backend configuration. Git ignores local environment files and runtime indexes.

To operate the pieces separately, use two PowerShell terminals. In **terminal A**, start at the project root:

```powershell
Set-Location backend
$env:COPILOT_PROVIDER = 'openrouter'
..\.venv\Scripts\python.exe -m copilot.importer --remote
..\.venv\Scripts\python.exe -m copilot.index
..\.venv\Scripts\python.exe -m uvicorn copilot.api:app --host 127.0.0.1 --port 8000
```

In **terminal B**, start at the project root:

```powershell
Set-Location frontend
npm.cmd run dev -- --port 5173 --strictPort
```

The API schema and interactive endpoints are available at **http://127.0.0.1:8000/docs**.

## First lesson · Northwind

> After the Northwind latency spike, what metric wording ended up approved for the public case study and what exactly can Sales share privately without triggering new legal approval?

This is upstream `qst_0346`. The three expected records answer different parts of it.

| Upstream record | Evidence to inspect |
|---|---|
| [Jira SUP-3812](https://github.com/onyx-dot-app/EnterpriseRAG-Bench/blob/d36685e273713975ee20299bbf1ab64165575b3c/generated_data/sources/jira/customer-support/SUP-3812-northwind-dedicated-latency-spike-during-interview-window.json) | The temporary capacity reduction and guidance to exclude the spike from measurement. |
| [GitHub PR 4879](https://github.com/onyx-dot-app/EnterpriseRAG-Bench/blob/d36685e273713975ee20299bbf1ab64165575b3c/generated_data/sources/github/redwood-docs/pr-4879-publish-northwind-customer-story-and-metrics-disclaimer.json) | Gateway p95 over a trailing seven-day window, the disclaimer, and final publication review. |
| [Gmail approval thread](https://github.com/onyx-dot-app/EnterpriseRAG-Bench/blob/d36685e273713975ee20299bbf1ab64165575b3c/generated_data/sources/gmail/michael_grant/20251004-northwind-public-case-study-and-logo-approval.json) | Customer wording for the observed 25–35% range and Legal's permission to share the PDF or URL one-to-one. |

1. Run **LLM only**. Open Evidence and confirm that the model received zero benchmark chunks.
2. Switch to **Search only**. Start with Hybrid and six chunks. Compare the returned document IDs with the three records above. Open Trace to see where vector and keyword rankings differ. Try a smaller cutoff, then the Jira filter.
3. Clear the filters and run **RAG**. Click a claim's E-number to focus its chunk. Open the upstream record or expand the exact ordered context. Compare the scope of the claim with the wording, dates and authority of its sources.
4. Open the question library. Try `qst_0421` for competing warm-pool TTLs. Check that the response accounts for the older runbook and the newer rule. Try `qst_0481` to see whether the model acknowledges the absent account-by-account budgets.

### Evaluate the answer you just saw

Run the original Northwind question in **RAG** mode. Open **Evaluation** next to **Trace**. If the studio was open during an update, stop it with Ctrl+C in its terminal and start it again with `.\Start-Studio.ps1 -Provider openrouter`. Refresh the browser and run the question again.

1. Read **Document retrieval**. Suppose six passages cover the three expected documents, with four passages from the same email thread. Hit rate is 100%, Precision@6 is 3/6 and Recall@6 is 3/3. Ask whether any passage actually states what Sales can send.
2. Choose **Run RAGAS evaluation**. This sends the saved question, evidence, response and applicable reference to the configured OpenRouter models. It makes multiple billable requests. Context precision judges each passage separately, so increasing Top K can increase cost. Opening the tab alone makes no judge calls.
3. Expand **Faithfulness** to check the judge’s claim verdicts, then **Answer correctness** to find missing facts. Check the approval thread for the one-to-one PDF and URL restriction. The judge can misread a passage. Review its reasons against the sources before relying on a score.
4. Expand **Context precision** and select an E-number to inspect the corresponding passage. Under **Compare generated and reference answers**, check whether the response covers the entire question.
5. Keep the question and mode unchanged. Change Hybrid to Semantic or try another Top K, then run again. Use **Compare with** to see changes from the earlier run in percentage points. Return to a previous result through **Run history**. The page keeps the last 20 runs until refresh.

| RAGAS metric | What the score measures |
|---|---|
| Faithfulness | Fraction of generated claims the judge considers supported by the passages |
| Context recall | Coverage of the reference statements in the passages |
| Context precision | Average precision at the ranks of passages judged useful for the reference |
| Answer relevancy | Similarity of the original question to three inferred questions. RAGAS 0.2.15 can return zero if it flags a noncommittal response. |
| Answer correctness | Factual agreement with the reference (75%) plus embedding similarity (25%) |

Use an unchanged, answerable benchmark question for all five metrics. Custom RAG questions can use faithfulness and answer relevancy. Search only supports the two context metrics for answerable benchmark questions. LLM only can use answer relevancy and, with a reference, answer correctness. Missing-information questions use a separate abstention check. Offline mock mode skips model judging. Unavailable and failed scores stay distinct from a measured zero.

The local API holds up to 64 recent runs in memory in one server process. `POST /api/evaluations/{request_id}` queues grading of that run. `GET /api/evaluations/{request_id}` returns progress and the report. A repeated start reuses the existing job. **Retry failed metrics** requests only missing scores. Restarting the API clears its cache. Keep this local teaching app on loopback or protect the API with authentication and spending controls before sharing access.

### Notebook · one controlled change

From the project root, use the same provider as the studio:

```powershell
$env:COPILOT_PROVIDER = 'mock'  # change to 'openrouter' for live generation and judging
.\.venv\Scripts\python.exe -m jupyter lab .\notebooks\Northwind.ipynb
```

Run all cells. The first result uses natural hybrid retrieval. The **controlled** runs use four pinned passages covering the Jira ticket, PR and two different portions of the approval thread. The full → withheld → restored comparison removes only the email chunk granting private distribution. It keeps the prompt, question, generator, temperature and remaining evidence order fixed. The restored prompt is byte-for-byte identical to the initial controlled prompt. Hosted model output can still vary.

**Retrieval failure observed in the offline run.** At six chunks, both strategies returned two of the three labeled Northwind documents. The Jira source was absent. Document recall was 2/3 even though hit rate was 1. Inspect the actual chunks before attributing an incomplete answer to the generator.

**Controlled unsupported claim.** Withhold the approval passage and pair the benchmark's private-sharing fact with the remaining three chunks. Those chunks document measurement, public wording and publication review. They provide no grant for private PDF/URL distribution. An answer asserting that permission now overstates its supplied context, even though the fact appears in the full corpus. The last notebook cell can give the reduced context and that claim to the live RAGAS judge.

## Dataset provenance and import

The sole corpus is Onyx's synthetic EnterpriseRAG-Bench at commit `d36685e273713975ee20299bbf1ab64165575b3c`. The upstream question file contains 500 records. We preserve the original question ID, wording, type, source types, gold answer, answer facts and expected document IDs. The upstream evaluator also supports correctness/completeness and document-label correction. This lesson holds the published labels fixed. [Pinned repository](https://github.com/onyx-dot-app/EnterpriseRAG-Bench/tree/d36685e273713975ee20299bbf1ab64165575b3c) · [Evaluation format](https://github.com/onyx-dot-app/EnterpriseRAG-Bench/blob/d36685e273713975ee20299bbf1ab64165575b3c/quickstart.md)

| Teaching case | Selected upstream question IDs |
|---|---|
| Direct lookup | qst_0001, qst_0063, qst_0073 |
| Multi-document project reasoning | qst_0346, qst_0341 |
| Conflicting evidence | qst_0421, qst_0427 |
| Missing information | qst_0481, qst_0486 |

The subset has **9 questions, 12 unique labeled documents and 6 related distractors**. The distractors come from other benchmark records about latency, invoices and burst capacity. `data/selection.json` pins each upstream path, ID and SHA-256. `data/manifest.json` distinguishes required documents and distractors. The upstream MIT license accompanies the data.

The source distribution includes the selection and upstream license. Run the importer once with internet access to fetch about 0.93 MB of public benchmark data. The generated corpus, manifest, questions and local evaluation results are excluded from Git.

From `backend`, choose one import command:

```powershell
# Fetch only the pinned question file and the 18 original documents
..\.venv\Scripts\python.exe -m copilot.importer --remote
# Use an existing Git checkout containing questions.jsonl and generated_data/sources
..\.venv\Scripts\python.exe -m copilot.importer --source 'D:\data\EnterpriseRAG-Bench'
```

The command validates file hashes (allowing Git's Windows line endings), document UUIDs and complete answerable evidence coverage before writing results. Source titles and searchable bodies follow each record's own `title_field_name` and `content_field_names`. Nested content stays in order. The normalizer retains timestamps, original location and source links when supplied. The pinned GitHub JSON is a verified record link. Only Jira records here define a `project` field. The importer leaves absent metadata empty.

**Missing-information spot checks on the 18 indexed records.** For `qst_0481`, the Proxima ticket mentions a single regional override, and the SLO page describes protection policy. Neither supplies the initial enterprise allowlist and each account's complete RPS/TPS/concurrency tuple. For `qst_0486`, the billing and usage material contains no per-request CO2e formula, regional carbon intensity factors or corresponding usage export field. Both records carry empty upstream evidence lists.

## Advanced RAG · compare the same question

Choose **Compare rankings** to run the same inputs sequentially. Mock mode compares the original order and MiniLM. Live mode adds a third run with Mistral 5 Nano and sends candidate text to OpenRouter. In RAG mode the three runs include three embedding and generation requests plus one listwise ranking request. The table shows the cost and tokens of ranking alone from the provider response. Compare results only for identical candidate orders. Use Run history → Evaluation for each run to fill in available RAGAS metrics, then return to Compare. Custom questions have no reference scores.

In Retrieval settings choose **Load 429 demo**. This sets RAG, Hybrid, no filters and one final passage. First run with Re-ranking off. Then enable it, run again and open Trace. Both runs remain in history. Look for the time in the evidence before judging the generated sentence.

In the mock example the initial answer quotes a customer complaint. MiniLM scores 20 question–passage pairs and promotes the Jira report containing **20 January 2026, approximately 09:10 PT**. Compare the extra milliseconds with the improvement. A reranker cannot recover a passage outside its candidate pool. It can also demote a useful source. Try “Which latency targets apply to short chat?” as a counterexample. Live embeddings can change both outcomes. Use the labeled Northwind question for reference-based evaluation. The custom 429 demo has no gold labels.

The first checked run downloads about 24 MB unless cached. To prefetch before class run `..\.venv\Scripts\python.exe -m copilot.rerank` from backend. The [MS MARCO MiniLM L6 v2 model](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2) is an Apache-2.0 cross-encoder. The CPU build uses quantized ONNX weights with SHA-256 verification. No query is sent to Hugging Face. The ranking score is a logit. It does not measure answer correctness.

## Local architecture

```mermaid
flowchart LR
  B[Verified benchmark import] --> D[Searchable documents]
  B --> Q[Offline questions and labels]
  D --> I[Split and synchronize]
  I --> V[(pgvector on AWS or local vectors)]
  I --> K[(BM25 postings)]
  UI[React studio] --> API[FastAPI]
  API --> P[Shared LangChain workflow]
  N[Notebook] --> P
  Q --> E[Paired evaluation]
  E --> P
  P --> R[Filtered retrieval and RRF]
  R --> V
  R --> K
  V --> M[Rank fusion for hybrid]
  K --> M
  M --> X[Optional MiniLM re-ranking]
  X --> C[Final top K context]
  C --> F[Format prompt]
  F --> G[OpenRouter chat]
  G --> A[Validate claim citations]
  A --> UI
  A --> J[RAGAS judge and JSON reports]
```

- **Ingestion.** Parse the normalized corpus, split each document into 1,500-character chunks with up to 180 characters of overlap, and prepend the source title. IDs contain upstream UUID, ordinal and a text fingerprint. Upsert changed chunks, refresh metadata and delete obsolete IDs. BM25 persists term counts, lengths and IDF over exactly the same chunk IDs. A file lock and pending marker block reads of incomplete syncs. Re-running repairs an interrupted ingest. Each embedding model/provider has its own persistent index under `runtime`.
- **Serving.** `backend/copilot/pipeline.py` exposes retrieval, ordered context assembly, LangChain prompt formatting and generation. LLM only skips retrieval. Search only stops after ranking. RAG sends the ordered context, validates structured claim references, and exposes exact chunk IDs. A generation/schema failure keeps the retrieved trace available for inspection. Metadata filters narrow both eligible sets before ranking. Hybrid uses up to `max(20, 4 × top_k)` candidates per path and sums `1/(60 + rank)` for each list in which a chunk appears. Scores and ranks are inspectable.
- **Evaluation.** The CLI syncs an isolated local test index under `runtime/evaluation-index` and replays every question in both strategies. Gold answers and expected IDs live in `data/evaluation` and never enter either search index or the generator prompt. The API exposes question text and opening document IDs to support the teaching UI.

## Evaluate and verify

From `backend`, run the repeatable no-key checks:

```powershell
$env:COPILOT_PROVIDER = 'mock'
..\.venv\Scripts\python.exe -m copilot.acceptance
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
..\.venv\Scripts\python.exe -m copilot.evaluate --top-k 6 --out ..\runtime\reports\mock
```

After adding the key, run these checks to exercise live embeddings, JSON generation, citations and RAGAS scoring. These commands make billable provider calls.

```powershell
$env:COPILOT_PROVIDER = 'openrouter'
..\.venv\Scripts\python.exe -m copilot.index
..\.venv\Scripts\python.exe -m copilot.acceptance
..\.venv\Scripts\python.exe -m copilot.evaluate --top-k 6 --out ..\runtime\reports\openrouter
Get-Content ..\runtime\reports\openrouter\aggregate.json
Get-Content ..\runtime\reports\openrouter\errors.json
```

**Document metrics.** Take the final `k` chunks, deduplicate their upstream document IDs in rank order, and apply a document cutoff of the same `k`. Duplicate chunks consume retrieval slots. Precision@k divides by the requested k, so unfilled document positions count as misses. Hit rate tests for at least one labeled document. Recall divides the number of distinct relevant hits by the distinct label count. Macro means use the seven labeled questions. Each metric includes its actual denominator.

**RAGAS.** The default batch run evaluates Context Recall and Faithfulness. Add `--full` to `python -m copilot.evaluate --top-k 6` for all five metrics on eligible OpenRouter questions. This runs both strategies across the full question library and uses more credits than grading one studio run. Reference-based metrics are skipped on missing-information questions. Faithfulness may be unscorable when there are no factual claims. For missing-information questions, the separate abstention score checks for a generated `partial` or `insufficient` status. Inspect any additional claims for support. Errors and nonfinite scores go to `errors.json` and are excluded from means. [RAGAS metric source](https://github.com/explodinggradients/ragas/tree/v0.2.15/src/ragas/metrics)

**Paired controls and exports.** Both arms use the same subset, embedding model, generator and prompt, generator temperature 0, final k and judge settings. Each per-question record includes the reference, expected IDs, ranking trace, retrieved IDs, exact ordered contexts, generated answer, citations, model settings, timings, scores and stage errors. `aggregate.json` reports per-strategy means, eligible counts, subset size and corpus hash. The CLI exits nonzero on evaluation errors. Omitting `--out` creates a timestamped run directory.

**Verified without an OpenRouter key.** All three import paths reproduced the subset. Re-ingestion held at 18 documents and 111 chunks with zero new embeddings. A shortened source and removed document exercised obsolete-chunk deletion and interrupted-ingest recovery. Real FastAPI, LangChain, local vectors, BM25 and React ran locally. Desktop/mobile Chrome checks exercised all modes, citation navigation, ranking traces, filter controls, question selection and history. The production frontend build and notebook execution passed. The HTTP contract test exercised real OpenAI-compatible clients and all five RAGAS metrics with scripted HTTP replies.

**Previous offline evaluation.** At k=6, semantic and hybrid each hit at least one labeled document for 7/7 eligible questions. Mean document recall was 0.881 and 0.952 respectively. The extractive fixture abstained on 0/2 missing-information questions in each arm. These are wiring-test observations using hashed token vectors. The mock report leaves model-judged scores empty. Evaluate your own OpenRouter runs to check model quality.
