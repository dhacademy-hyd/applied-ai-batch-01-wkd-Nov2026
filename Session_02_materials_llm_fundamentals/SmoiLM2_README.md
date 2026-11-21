# Run SmolLM2-135M locally in VS Code

Use `SmolLM2_Local_Demo.ipynb` to load a small language model on your CPU, inspect a sample of its learned weights, and generate a short text continuation. The demo uses the **base** SmolLM2-135M checkpoint. Internet access is needed for setup. Once setup is complete, the notebook can run offline.

## 1. Prepare the demo folder

1. Install [VS Code](https://code.visualstudio.com/Download) and its Microsoft [Python](https://marketplace.visualstudio.com/items?itemName=ms-python.python) and [Jupyter](https://marketplace.visualstudio.com/items?itemName=ms-toolsai.jupyter) extensions.
2. Install 64-bit [Python](https://www.python.org/downloads/) if needed. Use Python **3.13** on Windows or Apple silicon. For an **Intel Mac**, use Python **3.11** with the compatibility setup below. On a Mac, **Apple menu → About This Mac** identifies the chip or processor.
3. Create a folder called `LLM Weights Demo` and put the supplied `SmolLM2_Local_Demo.ipynb` inside it. In VS Code, use **File → Open Folder** to open that folder.
4. Download any missing files from the [SmolLM2-135M base model repository](https://huggingface.co/HuggingFaceTB/SmolLM2-135M/tree/main). Save them next to the notebook, keeping their original names. If you already have the files from this repository, reuse them. The weights file alone is about 269 MB.

| File | Purpose |
| --- | --- |
| `model.safetensors` | Learned model weights |
| `config.json` | Model architecture and dimensions |
| `tokenizer.json`, `tokenizer_config.json`, `special_tokens_map.json` | Tokenizer and its configuration |
| `vocab.json`, `merges.txt` | Token vocabulary and merge rules |
| `generation_config.json` | Default text generation settings |

## 2. Install the Python packages

Open **Terminal → New Terminal** in VS Code. Run only the commands for your operating system from inside `LLM Weights Demo`.

### Windows — PowerShell

```powershell
py -3.13 --version
py -3.13 -m venv .smollm-venv
.\.smollm-venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.smollm-venv\Scripts\python.exe -m pip install transformers ipykernel
```

If the launcher reports **No suitable Python runtime found**, run `py -0p` to list installed versions. You can use an installed Python 3.12 by replacing `-3.13` with `-3.12` in the first two commands.

### macOS — Apple silicon

```bash
python3.13 --version
python3.13 -m venv .smollm-venv
./.smollm-venv/bin/python -m pip install torch transformers ipykernel
```

Use a native ARM64 Python installation. You can check it with `python3.13 -c 'import platform; print(platform.machine())'`. It should print `arm64`.

### macOS — Intel

PyTorch’s prebuilt Intel Mac packages end at the 2.2 series. Use the pinned packages below with this demo’s Safetensors checkpoint. [PyTorch release files](https://pypi.org/project/torch/2.2.2/#files) · [Intel Mac support notes](https://discuss.pytorch.org/t/pytorch-2-6-0-installation-on-2019-macbook-intel/218576)

```bash
python3.11 --version
python3.11 -m venv .smollm-venv
./.smollm-venv/bin/python -m pip install "numpy<2" "torch==2.2.2" "transformers==4.48.3" ipykernel
```

## 3. Make the existing notebook portable

Open `SmolLM2_Local_Demo.ipynb`. The terminal commands above installed the dependencies in the notebook environment, so you can skip its original `%pip install` cell. If you want to use **Run All**, remove that setup cell or convert it to Markdown first.

In the model-loading cell, replace the hard-coded Windows path with the following line. Keep `from pathlib import Path` at the top of the cell.

```python
model_dir = Path.cwd()
```

Also use the following model-loading call. Calling `.float()` selects FP32 on CPU and works with both the older Transformers version used on Intel Macs and current versions.

```python
model = (
    AutoModelForCausalLM.from_pretrained(model_dir, local_files_only=True)
    .float()
    .eval()
)
```

Keep the existing tokenizer-loading call and the file check. Save the notebook.

## 4. Select the kernel and run

1. Click **Select Kernel** at the top right of the notebook. If needed, choose **Select Another Kernel → Python Environments**, then select `.smollm-venv`. [VS Code kernel selection](https://code.visualstudio.com/docs/datascience/jupyter-kernel-management)
2. Run the model-loading cell. Expect `Loaded on cpu` and **30 Transformer layers**.
3. Run the weights cell. Expect an embedding matrix shape of **(49152, 576)** and a printed sample of **10 rows × 8 values**. Each row in the matrix is the learned embedding for one token ID.
4. Run the generation cell. It should print the story prompt and the text the model adds to it. Try editing the prompt and rerunning just that cell.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `FileNotFoundError` for the model files | Run `print(Path.cwd())` in the notebook. It should show `LLM Weights Demo`. Open that folder directly in VS Code and confirm the checkpoint and tokenizer files are next to the notebook. Check for renamed downloads such as `model (1).safetensors`. |
| `ModuleNotFoundError` for `torch` or `transformers` | Run `import sys; print(sys.executable)` in a scratch cell. It should point inside `.smollm-venv`. If it does, rerun the package installation commands for your OS and restart the kernel. |
| VS Code cannot start the kernel after you move the folder | Create a fresh virtual environment in the new folder. If the copied environment still occupies `.smollm-venv`, use a fresh name such as `.smollm-venv-local` in the setup commands and select that kernel. |
| You are sharing the demo with another learner | Share the notebook and this README. Each learner can download the model files and create a virtual environment for their own operating system. |

[Model card](https://huggingface.co/HuggingFaceTB/SmolLM2-135M) · [PyTorch installation](https://pytorch.org/get-started/locally/) · [Transformers offline loading](https://huggingface.co/docs/transformers/installation#offline-mode)
