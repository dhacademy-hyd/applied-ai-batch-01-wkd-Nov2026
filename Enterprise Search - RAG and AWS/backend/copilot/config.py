import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from dotenv import load_dotenv
from .cloud import configure

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
load_dotenv(ROOT / "backend" / ".env")
configure()
os.environ["RAGAS_DO_NOT_TRACK"] = "true"
os.environ["ANONYMIZED_TELEMETRY"] = "False"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
RUNTIME = Path(os.getenv("COPILOT_RUNTIME", ROOT / "runtime")).resolve()
PROVIDER = os.getenv("COPILOT_PROVIDER", "openrouter")
if PROVIDER not in {"openrouter", "mock"}:
    raise ValueError("COPILOT_PROVIDER must be openrouter or mock.")
CHAT = os.getenv("OPENROUTER_CHAT_MODEL", "openai/gpt-4o-mini")
EMBED = os.getenv("OPENROUTER_EMBEDDING_MODEL", "openai/text-embedding-3-small")
JUDGE = os.getenv("OPENROUTER_EVALUATOR_MODEL", "openai/gpt-4o-mini")
BASE_URL = "https://openrouter.ai/api/v1"
EMBED_ID = EMBED if PROVIDER == "openrouter" else "test-token-hash-v1"
INDEX = (
    RUNTIME / "indexes" / PROVIDER / hashlib.sha256(EMBED_ID.encode()).hexdigest()[:12]
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
    ) as temp:
        temp.write(text)
    os.replace(temp.name, path)


def lines(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line
    ]


def questions():
    return lines(DATA / "evaluation" / "questions.jsonl")


def documents():
    return lines(DATA / "corpus" / "documents.jsonl")
