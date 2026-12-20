from dataclasses import dataclass, field
from pathlib import Path
import logging

from dotenv import dotenv_values


BACKEND = Path(__file__).resolve().parent
CATALOG = BACKEND.parent / "catalog"
DATA = BACKEND / "data"
DEFAULT_MODEL = "openai/text-embedding-3-small"
KEY_PLACEHOLDER = "replace-with-your-openrouter-key"
STRATEGIES = ("fixed", "headings")


@dataclass(frozen=True)
class Settings:
    model: str = DEFAULT_MODEL
    api_key: str = field(default="", repr=False)
    data_path: Path = DATA

    @classmethod
    def from_env_file(cls):
        env = dotenv_values(BACKEND / ".env", interpolate=False)
        key = (env.get("OPENROUTER_API_KEY") or "").strip()
        return cls(
            model=(env.get("EMBEDDING_MODEL") or "").strip() or DEFAULT_MODEL,
            api_key=key if key != KEY_PLACEHOLDER else "",
        )


def configure_logging():
    lab_logger = logging.getLogger("backend")
    if not lab_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s | %(message)s"))
        lab_logger.addHandler(handler)
    lab_logger.setLevel(logging.INFO)
    lab_logger.propagate = False
