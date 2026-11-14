# Set up VS Code for the Applied AI Engineering POCs

These instructions are for Windows 10 or 11. They cover running `.ipynb` notebooks directly
inside VS Code and running the separate Streamlit applications.

Use Python 3.12 for this course to match the environment used to verify the POCs. Install
VS Code and its extensions once. Prepare an environment for each POC you want to run.
No POC requires another POC's Python code or configuration.

## 1 Install Python

If `py -3.12 --version` already reports Python 3.12, continue to step 2.

For a new Windows setup:

1. Download and install the official [Python install manager](https://www.python.org/downloads/windows/).
2. Close and reopen your terminal after installation.
3. Install Python 3.12, then verify that it is available:

```powershell
py install 3.12
py -3.12 --version
```

The second command should print `Python 3.12.x`. Only continue once that works.
`py install` belongs to the current Python install manager; an older Python launcher does not
have that subcommand. The manager also provides the unambiguous command
`pymanager install 3.12` if an older launcher owns `py`.

If you already have a working Python 3.12 installation and `python --version` reports it,
you can use `python -m venv .venv` instead of the version-specific command in step 4.
Do not request an uninstalled version such as `py -3.11`.

## 2 Install VS Code and the Microsoft extensions

1. Download and install [Visual Studio Code](https://code.visualstudio.com/download).
2. Open VS Code.
3. Press **Ctrl+Shift+X** to open Extensions.
4. Install these extensions, checking that the publisher is **Microsoft**:

| Extension | Extension ID | Purpose |
|---|---|---|
| Python | `ms-python.python` | Python interpreter selection and Python editing |
| Jupyter | `ms-toolsai.jupyter` | Open and execute `.ipynb` notebooks |
| Pylance | `ms-python.vscode-pylance` | Recommended completion and type information; often installed with Python |

Reload VS Code if prompted. The extensions provide editor features; the Python runtime and
Python packages still need to be installed separately.

## 3 Open one POC folder

Extract any downloaded ZIP first. In VS Code, select **File > Open Folder** and choose the
individual POC folder, for example:

```text
session_01_materials/
  02_few_shot_prompting/       <-- open this folder
    02_few_shot_invoice_classification.ipynb
    requirements.txt
    .env
    README.md
```

For an application, open its own folder, such as `05_confidence_human_review`, which contains
`app.py` and its own samples. Trust the course folder when VS Code prompts, after checking
that it came from your trainer. Restricted Mode can prevent notebook execution.

Opening just one POC folder keeps the terminal location and `.env` path clear.

## 4 Create the environment and install the POC packages

Select **Terminal > New Terminal**. Check that its prompt points to the chosen POC folder.
Run these commands one at a time:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The final command must finish successfully before running the POC. Each POC supplies the
packages it needs; notebook requirements include `ipykernel`, which enables its Python kernel.

These commands use the environment's Python directly, so PowerShell activation is unnecessary.
You do not need to change PowerShell execution policies, and the prompt does not need to show
`(.venv)` for the environment to work.

Create the environment on your own laptop; do not copy a `.venv` from another computer.

## 5 Select the interpreter and notebook kernel

First select the project interpreter:

1. Press **Ctrl+Shift+P**.
2. Run **Python: Select Interpreter**.
3. Select the chosen POC's `.venv\Scripts\python.exe`.
4. If it is not listed, choose **Enter interpreter path** and browse to that file.

Then, for an `.ipynb` file, select its kernel separately:

1. Open the notebook.
2. Click **Select Kernel** in the upper-right corner, or click the currently selected kernel.
3. Choose **Select Another Kernel > Python Environments** if those options appear.
4. Select the same `.venv` environment.

The kernel executes notebook cells. Selecting an interpreter for ordinary Python files does not
replace checking the notebook's own kernel selection.

To confirm the selected kernel, temporarily run this notebook cell:

```python
import sys
from pathlib import Path

print("Python:", sys.executable)
print("Working folder:", Path.cwd())
```

The Python path should end in the chosen environment's `.venv\Scripts\python.exe`.
The working folder should normally be the POC folder opened in VS Code.

## 6 Create a personal OpenRouter account and buy API credits

For these POCs, each participant needs their own **OpenRouter account with prepaid API credits**.
Use **Standard pay-as-you-go**: buy credits and API requests deduct their usage cost from that balance.
This course setup does not require a recurring monthly subscription or a Business plan.
See [OpenRouter pricing](https://openrouter.ai/pricing) for the current account options.

### A Create the personal account

1. Open [OpenRouter](https://openrouter.ai/).
2. Select **Sign up** and register using an available sign-in method.
3. Complete any verification shown during registration and sign in.
4. If a workspace selector appears, use your own personal/default workspace for the course.

### B Add a starting credit balance

1. Open the [Credits page](https://openrouter.ai/settings/credits) while signed in.
2. Choose the option to add or buy credits.
3. For this course, start with **$10 of credits**; **$20** provides more room for repeated practice.
   These are suggested learning budgets, not mandatory charges or guaranteed usage allowances.
4. Review the credit amount, payment-processing/platform fee, any applicable taxes and the final
   amount before paying. The amount charged can exceed the credit balance you are purchasing.
5. Choose an available payment method and complete checkout. Use the payment methods offered
   to your account; availability can vary. Standard currently lists credit/debit cards among its options.
6. Return to Credits and confirm the purchased balance is available before running paid models.
7. For a controlled classroom budget, keep automatic top-up off initially. Add credits manually
   later if you need more practice.

OpenRouter's current [pricing page](https://openrouter.ai/pricing) lists a 5.5% Standard platform
fee on credit purchases, with applicable taxes separate. The [FAQ](https://openrouter.ai/docs/faq)
also lists a $0.80 minimum purchase fee. Review the actual checkout total, as terms and methods
can change. This guidance was checked on **14 November 2026**.

### C Create a course API key

1. Open [API Keys](https://openrouter.ai/settings/keys).
2. Choose **Create key** and use a recognizable name, such as `Applied-AI-Class-YourName`.
3. Set a credit/spending cap if offered; for example, a **$5 cap** for the initial exercises.
   This limits usage through that key; it does not purchase or add credits to the account.
4. Copy the generated secret into your local POC's `.env` as `OPENROUTER_API_KEY`.
5. Use your own key for the course. You can put that same personal key in your other POC `.env`
   files; you do not need to buy a separate plan or create another account for each POC.
   Calls through that key all use its account balance and key limit.

### D Run one small request and check usage

1. Finish the `.env` configuration in step 7 below.
2. In the few-shot notebook, select the correct kernel, set `LIVE = True`, run setup and the
   helper/contract cells, then run just the baseline classification cell.
3. Confirm that it returns a validated department.
4. Open [Activity](https://openrouter.ai/activity) to check the request, model and usage cost.
5. Check the remaining balance on the Credits page.

If you receive HTTP 401, check the key. If you receive HTTP 402, check both the account balance
and the API key's spending cap. A funded account can still be blocked by an exhausted key limit.
Do not repurchase credits repeatedly while investigating a pending payment; check the payment
status and use [OpenRouter support](https://openrouter.ai/support/) if you were charged but the
balance has not appeared.

## 7 Configure this POC's OpenRouter settings

Each learner should fill in their own credentials in that POC's `.env`. Distribute the course
files with blank credentials, using `.env.example` as the template.

```dotenv
OPENROUTER_API_KEY=your_actual_openrouter_key
OPENROUTER_MODEL=openai/gpt-4.1-mini
OPENROUTER_RESPONSE_FORMAT=json_schema
```

Save the file with **Ctrl+S**. Its name must be exactly `.env`, not `.env.txt`.
If `.env` is absent, copy `.env.example` and name the copy `.env`.
Do not put the key in a notebook cell or print it.

The notebooks load the path specified by `ENV_PATH`. If the printed configuration location
is incorrect, set it explicitly, for example:

```python
ENV_PATH = Path(r"C:\AI-Class\02_few_shot_prompting\.env")
```

Replace that example with your own file's location. The apps read `.env` next to their own
`app.py` automatically. Restart the kernel/app after changing credentials or the model, then
rerun configuration so the current values are loaded.

## 8 Run an independent notebook

1. Confirm that the notebook's kernel is selected.
2. Start with `LIVE = False` in its setup cell to rehearse without model calls.
3. Run the cells **from top to bottom**, using each cell's Run button or **Shift+Enter**.
4. To make real model requests, set `LIVE = True`, rerun the setup cell, and run the following cells.
5. Use **Restart Kernel**, followed by **Run All**, when you want a clean execution from the beginning.

You can run any notebook independently. You do not need another notebook, a Streamlit app,
JupyterLab, or a manually launched Jupyter server first. The Microsoft Jupyter extension starts
the selected local kernel for you.

Live model calls require internet access and may use OpenRouter credits. In the webpage notebook,
a nonempty `PAGE_URL` downloads the page even when `LIVE = False`; `LIVE` controls the model calls.
Set `PAGE_URL = ''` to use its embedded technical webpage without a webpage download.
Inspect the extracted source preview before requesting summaries.

A green completion check means the cell executed without an exception. It does not prove the
answer or extracted source content is correct.

## 9 Run an independent Streamlit application

Open the selected app folder, complete its environment/package setup, then run:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Open the local URL shown in the terminal, normally `http://127.0.0.1:8501`.
Leave that terminal running while using the app. Press **Ctrl+C** in that terminal to stop it.
Use Streamlit's launch command for these apps rather than VS Code's ordinary Run Python File button.

Start with **Offline demo** and a bundled sample. For live extraction, enter/select the OpenRouter
settings in the sidebar. Copy the whole app POC folder, including its samples, when moving it.

## Common problems

| Problem | What to check |
|---|---|
| `No suitable Python runtime found` | Install the requested runtime in step 1. Confirm `py -3.12 --version` before creating the environment. |
| `py install` is not recognized | You may have the older launcher. Install the current Python install manager; use `pymanager install 3.12` if available. |
| `requirements.txt` is not found | Open the individual POC folder and check the terminal location. |
| `ModuleNotFoundError` | Install requirements with that POC's `.venv\Scripts\python.exe`, then select the same notebook kernel. |
| VS Code asks for `ipykernel` | Install it into the selected environment, as shown below, then reselect the kernel. |
| PowerShell blocks activation | Use the explicit `.venv\Scripts\python.exe` commands above; activation is not required. |
| Notebook opens as raw JSON | Use **Reopen Editor With > Jupyter Notebook** and ensure Microsoft's Jupyter extension is enabled. |
| `NameError` for a helper or variable | Restart the kernel and execute all earlier cells in order. |
| Credentials are not found | Check the printed `.env` path, filename and saved values. Rerun setup after restarting the kernel. |
| OpenRouter HTTP 401 | Check the OpenRouter key in the current POC's `.env`. |
| OpenRouter HTTP 402 | Check the account credit balance and API key spending cap. |
| HTTP 400 or unsupported output format | Check the selected model/endpoint. Where supported by the POC, explicitly choose `json_object` or `prompt_only`. |
| Website extraction is short or blocked | Choose an accessible technical article or use the notebook's pasted-text fallback. |
| An updated notebook still shows old cells | Reopen the file from disk, restart the kernel, then run top to bottom. |

If necessary, install the kernel package explicitly from the POC folder:

```powershell
.\.venv\Scripts\python.exe -m pip install ipykernel
```

## Before the live class

- Python 3.12 is installed and the POC requirements are installed successfully.
- Microsoft Python and Jupyter extensions are enabled.
- The notebook kernel points to the intended `.venv`.
- The POC's `.env` has the learner's OpenRouter key and model, and the printed path is correct.
- The learner's personal OpenRouter account has credits available and the key's cap permits a test request.
- The notebook runs top to bottom in offline mode.
- One small live request works before the session begins.
- App demonstrations work with a bundled offline sample.

## Official references

- [Python on Windows](https://docs.python.org/3/using/windows.html)
- [VS Code on Windows](https://code.visualstudio.com/docs/setup/windows)
- [Python environments in VS Code](https://code.visualstudio.com/docs/python/environments)
- [Jupyter notebooks in VS Code](https://code.visualstudio.com/docs/datascience/jupyter-notebooks)
- [Selecting a Jupyter kernel](https://code.visualstudio.com/docs/datascience/jupyter-kernel-management)
- [OpenRouter pricing](https://openrouter.ai/pricing)
- [OpenRouter credits](https://openrouter.ai/settings/credits)
- [OpenRouter API keys](https://openrouter.ai/settings/keys)
- [OpenRouter FAQ](https://openrouter.ai/docs/faq)
- [OpenRouter activity](https://openrouter.ai/activity)
