# Run Qwen3 locally with Ollama

Run `qwen3:4b-instruct` on your laptop and call it from Python using Ollama’s OpenAI-compatible API. The model download is about 2.5 GB. After setup, local inference can run offline. There are no per-token charges or OpenRouter credits required.

## Windows

### 1. Check the hardware and install Ollama

- **OS:** Windows 10 22H2 or newer, or Windows 11.
- **CPU:** A modern 64-bit processor. An Intel Core i5-1235U is sufficient for this demo.
- **RAM:** 16 GB recommended. An 8 GB laptop may work with short prompts and few apps open.
- **Disk:** Allow about 10 GB free for Ollama, the model, and setup files.
- **GPU:** Optional. Compatible NVIDIA and AMD GPUs can accelerate inference. Intel Iris Xe can work through Vulkan and uses shared system RAM.
- **Python:** Python 3.11 or newer for the API example. The commands below use Python 3.13.

Download and run [OllamaSetup.exe](https://ollama.com/download/windows). Close PowerShell after installation, then open a new window and run:

```powershell
ollama --version
py -0p
Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion
```

You can also open **Task Manager → Performance → GPU** to check the adapter name and its dedicated and shared memory.

### 2. Start the local server

Open a PowerShell window for the server. Leave it open while you run the demo.

**If you have a GPU**, start with:

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11435'
$env:OLLAMA_VULKAN = '1'
$env:OLLAMA_IGPU_ENABLE = '1'
ollama serve
```

The Vulkan and integrated GPU settings enabled GPU inference on the Intel Iris Xe used for this demo. Ollama can select other supported GPU backends on compatible hardware.

**If you have no usable GPU, or the Vulkan server fails to start**, stop the test server with `Ctrl+C`, then start it with these settings:

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11435'
$env:OLLAMA_VULKAN = '0'
$env:OLLAMA_IGPU_ENABLE = '0'
ollama serve
```

Ollama falls back to CPU when no supported GPU is available. These settings disable Vulkan and integrated GPU discovery. A supported discrete GPU may still be selected. The CPU-only request below lets you verify CPU execution explicitly.

### 3. Download the model and check the processor

Open a **second PowerShell window**:

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11435'
ollama pull qwen3:4b-instruct
ollama run qwen3:4b-instruct "Reply with the word ready."
ollama ps
```

Expect `ready`. Read `PROCESSOR` while the model is still loaded:

- `100% GPU` means the model was fully offloaded.
- A `CPU/GPU` split means partial offload.
- `100% CPU` means the request ran on CPU. You can continue with the API example.

If Iris Xe appears in Windows but Ollama uses CPU, check the `ollama serve` window for `Vulkan`, `Intel`, and `offload` messages. To confirm that a specific request runs on CPU even with a supported GPU present:

```powershell
ollama stop qwen3:4b-instruct

$cpuBody = @{
    model = 'qwen3:4b-instruct'
    messages = @(@{ role = 'user'; content = 'Reply with the word ready.' })
    stream = $false
    options = @{ num_gpu = 0; num_ctx = 4096 }
} | ConvertTo-Json -Depth 5

(Invoke-RestMethod -Uri 'http://127.0.0.1:11435/api/chat' `
    -Method Post -ContentType 'application/json' -Body $cpuBody).message.content

ollama ps
```

Run `ollama stop qwen3:4b-instruct` again before switching back to the normal GPU test, so Ollama reloads the model.

### 4. Call the model from Python

Open PowerShell in the folder where you want to keep the script:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install openai
```

Save the following as `local_qwen.py`, or update the same settings in your existing OpenRouter script:

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://127.0.0.1:11435/v1",
    api_key="ollama",
)

response = client.chat.completions.create(
    model="qwen3:4b-instruct",
    messages=[
        {"role": "user", "content": "Explain a database index in two sentences."}
    ],
)

print(response.choices[0].message.content)
```

```powershell
.\.venv\Scripts\python.exe .\local_qwen.py
```

`ollama` is a placeholder for the Python SDK. The local server requires no API key. The Python script uses whichever processor Ollama selects for the model. The `/api/chat` example above explicitly requests CPU for that request.

If `ollama` is unrecognized, reopen PowerShell after installation. If `ollama serve` reports a bind error on `11435`, check whether your earlier test server is still running and reuse it or stop it with `Ctrl+C` before restarting.

[Windows installation](https://docs.ollama.com/windows) · [GPU support](https://docs.ollama.com/gpu) · [GPU selection settings](https://github.com/ollama/ollama/blob/main/envconfig/config.go) · [OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility)

## macOS

### 1. Check the hardware and install Ollama

- **OS:** macOS Sonoma 14 or newer.
- **Apple silicon:** M-series Macs support CPU and GPU inference. Ollama uses Metal for GPU acceleration.
- **Intel Mac:** Ollama runs on CPU.
- **RAM:** 16 GB unified or system memory recommended. An 8 GB Mac may work with short prompts and few apps open.
- **Disk:** Allow about 10 GB free for Ollama, the model, and setup files.
- **Python:** Python 3.11 or newer for the API example.

In **Apple menu → About This Mac**, check whether the Mac shows an Apple M-series **Chip** or an Intel **Processor**. You can also run:

```bash
sw_vers -productVersion
system_profiler SPHardwareDataType | grep -E 'Chip:|Processor Name:|Memory:'
```

Download [Ollama for macOS](https://ollama.com/download/mac), open the installer, and move Ollama into **Applications**. Then run:

```bash
open -a Ollama
```

On the first launch, allow Ollama to install its command-line link if prompted. Open a new Terminal window:

```bash
ollama --version
python3 --version
```

### 2. Download the model and check the processor

Leave the Ollama app running. It serves the local API on port `11434`. In Terminal, run:

```bash
export OLLAMA_HOST=127.0.0.1:11434
ollama pull qwen3:4b-instruct
ollama run qwen3:4b-instruct "Reply with the word ready."
ollama ps
```

Expect `ready`. On Apple silicon, `100% GPU` or a `CPU/GPU` split confirms Metal offload. On Intel Macs, expect `100% CPU`. CPU inference uses the same model and API endpoint.

To verify CPU execution on an Apple silicon Mac, unload the current model and send a CPU-only request:

```bash
ollama stop qwen3:4b-instruct

curl -fsS http://127.0.0.1:11434/api/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "qwen3:4b-instruct",
    "messages": [{"role": "user", "content": "Reply with the word ready."}],
    "stream": false,
    "options": {"num_gpu": 0, "num_ctx": 4096}
  }'

ollama ps
```

The response is JSON. Check `message.content` for `ready` and `PROCESSOR` for `100% CPU`. Before returning to the normal Metal test, run `ollama stop qwen3:4b-instruct` so Ollama reloads the model.

### 3. Call the model from Python

Open Terminal in the folder where you want to keep the script:

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install openai
```

Save this as `local_qwen.py`:

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://127.0.0.1:11434/v1",
    api_key="ollama",
)

response = client.chat.completions.create(
    model="qwen3:4b-instruct",
    messages=[
        {"role": "user", "content": "Explain a database index in two sentences."}
    ],
)

print(response.choices[0].message.content)
```

```bash
./.venv/bin/python local_qwen.py
```

Keep the Ollama app open while running the script. If you get `Connection refused`, launch Ollama again with `open -a Ollama` and retry. If `ollama ps` is empty, send a prompt and run it again while the model is loaded.

[macOS installation](https://docs.ollama.com/macos) · [Metal support](https://docs.ollama.com/gpu) · [Checking GPU offload](https://docs.ollama.com/faq#how-can-i-tell-if-my-model-was-loaded-onto-the-gpu) · [CPU-only request option](https://github.com/ollama/ollama/issues/9046)