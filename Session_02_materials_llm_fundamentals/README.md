# Session 02: LLM Fundamentals and Local Inference

**Applied AI Engineering · Batch 01 WKD November 2026 · DH Academy**

Explore what a language model stores, how text becomes tokens, and how to run inference on your own laptop. These materials provide two complementary demos: inspecting SmolLM2 weights directly with Transformers and PyTorch, then calling a model served by Ollama through a local API.

## Start with these two guides

| Demo | Setup guide | Notebook | What you will explore |
| --- | --- | --- | --- |
| 1. Inspect a local model | [SmolLM2 setup and walkthrough](SmoiLM2_README.md) | [SmolLM2_Local_Demo.ipynb](SmolLM2_Local_Demo.ipynb) | Load the supplied checkpoint on CPU, inspect token embeddings, and generate text continuations. |
| 2. Call a local model server | [Qwen3 with Ollama setup](localLLM_README.md) | [local_llm_serve.ipynb](local_llm_serve.ipynb) | Serve Qwen3 locally, call its OpenAI-compatible endpoint, and check CPU or GPU execution. |

Follow each linked guide for the operating-system-specific Python, package, model, and server setup. The filename `SmoiLM2_README.md` is preserved from the supplied materials.

## Learning goals

- Distinguish model architecture, learned weights, tokenizer files, and generation settings.
- See how token IDs map to rows in an embedding matrix.
- Inspect SmolLM2's 30 Transformer layers and its `(49152, 576)` embedding matrix.
- Generate a continuation with a base language model and compare it with an instruction model's chat response.
- Compare loading a model inside Python with sending requests to a separate local model server.
- Identify where inference runs and verify CPU or GPU usage.

## Get the materials

The supplied `model.safetensors` checkpoint is approximately **269 MB** and is stored with **Git LFS**. Install [Git LFS](https://git-lfs.com/) before cloning so the checkpoint is downloaded with the repository:

```bash
git lfs install
git clone https://github.com/dhacademy-hyd/applied-ai-batch-01-wkd-Nov2026.git
cd applied-ai-batch-01-wkd-Nov2026/Session_02_materials_llm_fundamentals
git lfs pull
```

For an existing clone, run `git pull --ff-only` from the repository root, then `git lfs install` and `git lfs pull`. If the weights file contains a few lines beginning with `version https://git-lfs.github.com/spec/v1`, you have an LFS pointer rather than the checkpoint; run `git lfs pull` to retrieve the actual weights. You can also use the model download linked in the [SmolLM2 guide](SmoiLM2_README.md).

Open this session folder directly in VS Code. Create a fresh virtual environment on your laptop and select it as the notebook kernel, following the relevant setup guide.

## Recommended demo order

### 1. Inspect SmolLM2 weights and generate text

1. Follow [SmoiLM2_README.md](SmoiLM2_README.md) to install the dependencies for your operating system.
2. Open [SmolLM2_Local_Demo.ipynb](SmolLM2_Local_Demo.ipynb). Its supplied model-loading cell contains the trainer's local Windows path. Follow the guide's portability step to replace it with `model_dir = Path.cwd()` and use the documented model-loading call.
3. Select the virtual environment's kernel and run the cells in order. The guide explains when to skip the notebook's original installation cell.
4. Inspect the embedding matrix, then change the generation prompt and compare the continuations. SmolLM2-135M here is a **base model**; use the exercise to study text continuation rather than expect a chat assistant's instruction-following behavior.

### 2. Call Qwen3 through Ollama

1. Follow [localLLM_README.md](localLLM_README.md) to install Ollama, download `qwen3:4b-instruct`, and start the local server.
2. Open [local_llm_serve.ipynb](local_llm_serve.ipynb) with a kernel that has the `openai` package installed.
3. Match the notebook's `base_url` to your server: the Windows guide uses `http://127.0.0.1:11435/v1`; the default macOS setup uses `http://127.0.0.1:11434/v1`.
4. Run the request cell, change the prompt, and use `ollama ps` to check where the model is running. The notebook currently contains an AI interview prompt; you can replace it with the database-index example from the guide.

The SDK's `api_key="ollama"` is a placeholder for the local endpoint. These demos do not require an OpenRouter key or a `.env` file. Initial package and model downloads need internet access; after setup, inference can run locally offline. The bundled checkpoint belongs to the SmolLM2 demo; Qwen3 is downloaded separately through Ollama.

## Files in this folder

| File(s) | Purpose |
| --- | --- |
| `SmoiLM2_README.md` | Detailed SmolLM2 setup, portability changes, expected output, and troubleshooting. |
| `localLLM_README.md` | Detailed Ollama/Qwen3 setup and CPU/GPU checks for Windows and macOS. |
| `SmolLM2_Local_Demo.ipynb` | Direct model loading, embedding inspection, and text generation. |
| `local_llm_serve.ipynb` | Local model API calls using the OpenAI Python SDK. |
| `model.safetensors` | SmolLM2-135M learned weights, stored through Git LFS. |
| `config.json` | Model architecture and dimensions. |
| `generation_config.json` | Default generation settings. |
| `tokenizer.json`, `tokenizer_config.json`, `special_tokens_map.json` | Tokenizer data, configuration, and special tokens. |
| `vocab.json`, `merges.txt` | Token vocabulary and merge rules. |

The supplied notebooks, guides, and model files are preserved as provided. The machine-specific `.smollm-venv` environment and `.env` files are excluded; recreate the environment using the linked guides.

[Back to the course](../README.md) · [Session 01: Prompt Engineering](../session-01-prompt-engineering/README.md)
