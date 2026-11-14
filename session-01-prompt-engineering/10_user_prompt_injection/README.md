# 10 user prompt injection

Demonstrate direct user-prompt injection, compare message boundaries, validate output and keep approval in application code. Separate from the document-injection POC.

Open `10_user_prompt_injection.ipynb` directly in VS Code. Select your prepared Python kernel, then run cells
top to bottom. No app, other notebook, source module or sample file needs to be copied or run first.
All helpers and fictional inputs are inside the notebook.

For a fresh environment, install `requirements.txt` into the same Python environment used by the kernel.
Create a local `.env` by copying `.env.example`. Fill in `OPENROUTER_API_KEY` and `OPENROUTER_MODEL`.
The setup cell reads `.env` from the kernel working directory and prints the exact path it checks.
Change `ENV_PATH` there if necessary. A copied notebook can prompt for the key without a `.env` file.

Start with `LIVE = False`. Set it to `True` and rerun setup for actual model calls. Optional experiment
loops have their own false-by-default toggle; their headings state how many additional requests they use.
No fabricated model output or benchmark result is presented as an actual live result.

Output format defaults to JSON Schema. For a supporting endpoint choose `json_schema`, or explicitly
choose `json_object` / `prompt_only` in this POC's `.env` when appropriate. Pydantic validation remains active.
The parser accepts one surrounding Markdown code fence but never repairs invalid JSON values.
