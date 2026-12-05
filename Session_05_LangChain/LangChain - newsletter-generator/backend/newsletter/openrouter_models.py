import os
import re

from langchain_openai import ChatOpenAI

from .chains import build_chains
from .model_calls import MODEL_TIMEOUT_SECONDS
from .models import Review
from .trace import RunError

MODEL_SETTINGS = {
    "summary": "OPENROUTER_SUMMARIZER_MODEL",
    "writer": "OPENROUTER_WRITER_MODEL",
    "evaluator": "OPENROUTER_EVALUATOR_MODEL",
}


def configured_model_ids(settings):
    default = settings.get("OPENROUTER_MODEL", "").strip()
    models = {stage: settings.get(name, "").strip() or default for stage, name in MODEL_SETTINGS.items()}
    invalid = [MODEL_SETTINGS[stage] for stage, model in models.items()
               if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.:-]+", model) or model == "provider/model-name"]
    if invalid:
        raise RunError("model_configuration", f"Set {', '.join(invalid)} or provide OPENROUTER_MODEL as a shared fallback, then restart FastAPI.")
    return models


def build_openrouter_chains():
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key or key == "your_openrouter_api_key":
        raise RunError("model_configuration", "Set OPENROUTER_API_KEY in backend/.env and restart FastAPI.")
    models = configured_model_ids(os.environ)

    def chat_model(model_id):
        return ChatOpenAI(model=model_id, api_key=key, base_url="https://openrouter.ai/api/v1",
                          timeout=MODEL_TIMEOUT_SECONDS, max_retries=0, use_responses_api=False)

    evaluator = chat_model(models["evaluator"]).bind(
        response_format={"type": "json_schema", "json_schema": {
            "name": "newsletter_review", "strict": True, "schema": Review.model_json_schema(),
        }},
        extra_body={"provider": {"require_parameters": True}},
        max_tokens=3000,
    )
    return build_chains(chat_model(models["summary"]), chat_model(models["writer"]), evaluator, model_ids=models)
