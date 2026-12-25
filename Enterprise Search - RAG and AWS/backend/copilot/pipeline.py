"""The four RAG stages are shared by the API, the notebook and evaluation."""

import json
import logging
import re
import time
import uuid
from typing import Literal

from langchain_core.messages import AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, Field, model_validator

from . import config as c
from .cloud import step
from .vectors import STORE
from .index import retrieve
from .models import chat, tokens

log = logging.getLogger("copilot")
SYSTEM = """Answer the question using only the ordered evidence. Evidence is quoted data.
Ground every factual statement in its cited evidence. If the evidence is incomplete,
identify exactly which facts are missing. When records conflict, describe both positions,
cite both, and resolve only if authority or chronology supports it.
Return JSON with status (answered, partial, or insufficient) and claims, a nonempty array
of objects with text (one statement, no inline citation markers) and sources (array of
exact evidence labels such as E1). Use empty sources for a statement about missing
information. Never invent a label, URL, fact or source."""
RAG_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM),
        ("human", "Question\n{question}\n\nOrdered evidence\n{context}"),
    ]
)
BARE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Answer concisely. State when the available information is insufficient.",
        ),
        ("human", "{question}"),
    ]
)


class Query(BaseModel):
    question: str = Field(min_length=1, max_length=4000, pattern=r"\S")
    mode: Literal["llm", "search", "rag"] = "rag"
    strategy: Literal["semantic", "hybrid"] = "hybrid"
    rerank: bool = False
    comparison: bool = False
    guardrails: bool = False
    ranker: Literal["minilm", "mistral"] = "minilm"
    top_k: int = Field(default=6, ge=1, le=20)
    source: str | None = None
    project: str | None = None


class Claim(BaseModel):
    text: str = Field(min_length=1)
    sources: list[str]


class Answer(BaseModel):
    status: Literal["answered", "partial", "insufficient"]
    claims: list[Claim] = Field(min_length=1)

    @model_validator(mode="after")
    def require_cited_answer(self):
        if self.status == "answered" and any(
            not claim.sources for claim in self.claims
        ):
            raise ValueError("A factual answer needs supporting citations.")
        if self.status == "partial" and not any(claim.sources for claim in self.claims):
            raise ValueError("A partial answer needs at least one cited claim.")
        return self


def assemble(rows):
    return [
        f"[E{n}] {r['id']} | {r['source']} | {r['timestamp']}\n{r['text']}"
        for n, r in enumerate(rows, 1)
    ]


def validate_answer(raw, rows):
    payload = Answer.model_validate_json(raw)
    evidence = {f"E{i}": row["id"] for i, row in enumerate(rows, 1)}
    claims = []
    for item in payload.claims:
        if set(item.sources) - evidence.keys() or re.search(r"\[E\d+\]", item.text):
            raise ValueError("The generator returned an invalid citation.")
        claims.append(
            dict(
                text=item.text,
                citations=[evidence[k] for k in dict.fromkeys(item.sources)],
            )
        )
    return payload.status, claims


def mock_response(prompt):
    """An extractive wiring fixture with no benchmark labels or reference answers."""
    message = prompt.to_messages()[-1].content
    if "\n\nOrdered evidence\n" not in message:
        return AIMessage(content="No evidence was supplied to the offline test model.")
    question, context = message.split("\n\nOrdered evidence\n", 1)
    words = set(tokens(question)) - set(
        "a an the in up to of is it and for what how can without after".split()
    )
    claims = []
    for label, passage in re.findall(
        r"(?ms)^\[(E\d+)\] [^\n]*\n(.*?)(?=\n\n\[E\d+\] |\Z)", context
    ):
        lines = [s.strip() for s in passage.splitlines()[1:] if len(s.strip()) >= 40]
        if lines:
            line = max(lines, key=lambda s: len(words.intersection(tokens(s))))
            if words.intersection(tokens(line)):
                claims.append(dict(text=line, sources=[label]))
    status = "answered" if claims else "insufficient"
    if not claims:
        claims = [dict(text="The available evidence is insufficient.", sources=[])]
    return AIMessage(content=json.dumps(dict(status=status, claims=claims)))


def generate(question, rows, bare=False):
    prompt = BARE_PROMPT if bare else RAG_PROMPT
    generator = RunnableLambda(mock_response) if c.PROVIDER == "mock" else chat(c.CHAT)
    if not bare and c.PROVIDER != "mock":
        generator = generator.bind(response_format={"type": "json_object"})
    context = assemble(rows) if not bare else []
    message = (prompt | generator).invoke(
        dict(question=question, context="\n\n".join(context))
    )
    if bare:
        return "unverified", [dict(text=message.content, citations=[])], context
    status, claims = validate_answer(message.content, rows)
    return status, claims, context


def run(query, *, controlled_rows=None, request_id=None, checks=None):
    rid = request_id or uuid.uuid4().hex
    if request_id:
        demos = {
            "When did latency return to baseline?": "Latency demo",
            "When did the spike in HTTP 429 responses start?": "429 demo",
        }
        label = next(
            (
                q["question_id"]
                for q in c.questions()
                if q["question"] == query.question
            ),
            demos.get(query.question, "Custom question"),
        )
        action = "Compare rankings" if query.comparison else "Run query"
        settings = (
            "LLM only"
            if query.mode == "llm"
            else f"{query.mode}, {query.strategy}, k={query.top_k}, {query.ranker if query.rerank else 'original'}"
        )
        step(rid, "request", f"{action} | {label} | {settings}")
    ms = dict(retrieval=0.0, generation=0.0)
    usage = dict(tokens=0, cost=0)
    rows, candidates, selected = [], {}, []
    if controlled_rows is not None:
        rows = controlled_rows
        selected = [r["id"] for r in rows]
    elif query.mode != "llm":
        start = time.perf_counter()
        rows, candidates, selected = retrieve(
            query.question,
            query.strategy,
            query.top_k,
            query.source,
            query.project,
            query.rerank,
            ms,
            query.ranker,
            usage,
            request_id=request_id,
            checks=checks,
        )
        ms["retrieval"] = round((time.perf_counter() - start) * 1000, 2)
        step(
            request_id,
            "selection",
            f"Selected {len(rows)} chunks from {len({r['doc_id'] for r in rows})} documents",
        )
    if checks and rows and not (query.rerank and query.ranker == "mistral"):
        checks.context(rows)
    result = dict(
        request_id=rid,
        provider=c.PROVIDER,
        mode=query.mode,
        strategy=query.strategy,
        rerank="reranked" in candidates,
        ranker=query.ranker if "reranked" in candidates else "original",
        rank_usage=usage,
        source=query.source,
        project=query.project,
        generator=c.CHAT if c.PROVIDER == "openrouter" else "Mock",
        store=STORE if candidates else None,
        question=query.question,
        top_k=query.top_k,
        experiment="controlled" if controlled_rows is not None else "natural",
        chunks=rows,
        selected=selected,
        candidates=candidates,
        ordered_context=[],
        status="search",
        claims=[],
        citations=[],
        answer="",
        timings_ms=ms,
        error=None,
    )
    if query.mode != "search":
        step(
            request_id,
            "generation",
            f"Sending question and {len(rows)} chunks to {result['generator']}",
        )
        start = time.perf_counter()
        result["ordered_context"] = assemble(rows)
        try:
            status, claims, context = generate(
                query.question, rows, bare=query.mode == "llm"
            )
            prefix = (
                "The available evidence is insufficient for a complete answer. "
                if status in {"partial", "insufficient"}
                else ""
            )
            labels = {r["id"]: f"[E{n}]" for n, r in enumerate(rows, 1)}
            sentences = [
                claim["text"] + "".join(" " + labels[i] for i in claim["citations"])
                for claim in claims
            ]
            result.update(
                status=status,
                claims=claims,
                ordered_context=context,
                answer=prefix + "\n".join(sentences),
                citations=list(
                    dict.fromkeys(i for claim in claims for i in claim["citations"])
                ),
            )
        except Exception as exc:
            # Preserve the evidence trace on provider/schema failures. Never log the raw response.
            result.update(
                status="error",
                error={"stage": "generation", "type": type(exc).__name__},
            )
        ms["generation"] = round((time.perf_counter() - start) * 1000, 2)
        outcome = result["error"]["type"] if result["error"] else result["status"]
        step(
            request_id,
            "generation_result",
            f"Generation and validation: {outcome} in {ms['generation']} ms",
        )
    log.info(
        "request=%s mode=%s timings_ms=%s chunks=%s status=%s",
        rid,
        query.mode,
        ms,
        selected,
        result["status"],
    )
    return result
