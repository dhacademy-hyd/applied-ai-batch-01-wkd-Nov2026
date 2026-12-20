# Laptop Finder for Local AI

A retrieval lab for comparing embeddings, chunking, BM25, cosine search, and reciprocal rank fusion. The catalog contains 50 fictional laptop configurations with realistic-looking specifications. FastAPI serves the browser UI and Chroma stores the vectors on disk. OpenRouter supplies the embeddings.

## Windows setup

Use 64-bit Python 3.13, the version verified for this project. Run these commands in PowerShell from the project folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item -LiteralPath backend\.env.example -Destination backend\.env
notepad backend\.env
```

Replace the placeholder in `backend/.env` with your OpenRouter API key. Leave `EMBEDDING_MODEL` set to `openai/text-embedding-3-small` for the class.

Below command prepares the laptop catalog for search. Run it in PowerShell from the project folder after adding your OpenRouter API key to backend/.env.

.\.venv\Scripts\python.exe uses the Python installed in this project’s virtual environment.
-m backend.index_catalog runs the project’s catalog indexing script. It reads the Markdown spec sheets, splits them into passages, asks OpenRouter to turn those passages into vectors, and saves the two chunking indexes in Chroma on disk.

```powershell
.\.venv\Scripts\python.exe -m backend.index_catalog
```

Below command starts the Laptop Finder web app. Run it from the project folder after indexing the catalog.

.\.venv\Scripts\python.exe uses the project’s Python environment.
-m uvicorn backend.main:app starts the Uvicorn web server and loads the FastAPI app named app from backend/main.py.
--host 127.0.0.1 --port 8000 makes the app available on your computer at http://127.0.0.1:8000.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [the lab](http://127.0.0.1:8000/). Indexing makes batched requests and builds the two collections under `backend/data/`. Restarting FastAPI reopens those collections from disk. After catalog edits, rerun the indexing command. After an embedding-model change, rebuild with the new model and restart FastAPI before looking up passages. Each successful rebuild activates a fresh generation. With the app and indexer stopped, you can remove older `index-*` folders that are absent from `backend/data/active-index.json` to reclaim disk space.

## Live demo

1. Start in **Vector metrics**. Compare how vector direction, magnitude, and straight-line separation produce three different orders from the same vectors.
2. In **Search**, select **Exact SKU** and search. Read the Specifications passage and compare the SKU with the similar Kite Studio 14 configurations. Try **Paraphrased workload** next and compare which methods find the transcription passage.
3. Run **SKU + workload** and **Chunk boundary** under each chunking strategy. Inspect the displayed source lines and original sections. Observe what happens when a chunk contains the exact identifier, the workload wording, or both.
4. Run **Numeric filters** with its preset values, at least 12 GB dedicated VRAM and at most 1.65 kg. Clear the filters and rerun the same text to see which machines re-enter the candidate pool.
5. Run all six presets and expand **Judged passages** to see the accepted evidence. Drag **Results per method (K)** from 1 to 6 to compare Hit Rate, Precision, and Recall. The slider starts at 3. The browser can change the cutoff for an existing search or scorecard without sending another embedding request. Switch strategies to revisit each completed table.

Select a section heading or a notes link to open its study notes on the right. Each note includes a short explanation and something to try in class.

### Reading the scorecard

- **Hit Rate@K** is the fraction of presets that found at least one judged passage among their first K results.
- **Precision@K** is the number of distinct judged passages found divided by K. Empty result slots and repeated chunks of the same judged evidence earn zero credit.
- **Recall@K** is the number of distinct judged passages found divided by the number judged relevant for that preset. Judgments include the preset's filters and use the same file, section, and excerpt across chunking strategies.

The summary averages the per-preset precision and recall scores equally across the six presets. These scores describe the lab's curated judgments.

Fixed windows use 36 whitespace-delimited tokens with 9 tokens of overlap. The other index uses one chunk per Markdown section. The results are passages, so several chunks can represent one laptop. The filters apply before ranking to all three methods. BM25 ranks chunks with query-token matches and keeps full SKU tokens. An eligible query is embedded once, and its Chroma cosine ranking feeds semantic search and RRF. RRF sums `1 / (60 + rank)` over the full ranked lists before taking the top K. A query with zero eligible chunks makes zero embedding calls.

## Verification

Run the credential-free suite after installing dependencies. It uses deterministic substitute embeddings, a real persistent Chroma database built in a separate process, and the FastAPI endpoints. These checks cover chunk provenance, filters, exact SKU matching, model-mismatch handling, and preset evaluation.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

**OpenRouter smoke test.** With your key and internet access, run the indexing and startup commands above. The lab header should show 50 laptops and both chunk counts. Search **Exact SKU** and confirm that Keyword returns `KITE-S14-12`, Semantic and Hybrid populate, and the console shows one query embedding call. Switch strategies and search again. Stop and restart FastAPI without running the indexer, then verify that the same search works. Run all six presets to obtain the live model's Hit Rate, Precision, and Recall values. [OpenRouter embeddings API](https://openrouter.ai/docs/api/api-reference/embeddings/create-embeddings)
