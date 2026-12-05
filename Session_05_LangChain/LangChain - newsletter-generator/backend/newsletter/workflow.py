from langchain_core.runnables import RunnableLambda
from langsmith import tracing_context

from .articles import ArticleError, relevant_excerpts
from .chains import chain_input
from .model_calls import ModelCallError, RETRYABLE_OUTPUT_CODES, invoke_model
from .models import SOURCE_IDS
from .trace import RunError

MAX_REVISIONS = 2
REVIEW_FORMAT_RETRY = (
    "The previous response failed validation. Return only one complete JSON object. "
    "Use exactly verdict and issues. If you pass the draft, use an empty issues array. "
    "If you request a revision, list the necessary fixes with valid source IDs."
)


def report_model_failure(trace, stage, failure, **context):
    trace.emit(stage, "failed", str(failure), code=failure.code, upstream_status=failure.upstream_status, **context)
    return RunError(failure.code, str(failure), failed_stage=stage, upstream_status=failure.upstream_status, **context)


async def load_articles(urls, fetcher, trace):
    articles = []
    for article_id, url in zip(SOURCE_IDS, urls, strict=True):
        trace.emit("fetch", "started", "Fetching article", article_id=article_id)
        try:
            article = await fetcher(article_id, url)
        except ArticleError as exc:
            trace.emit("fetch", "failed", str(exc), article_id=article_id)
            raise RunError("article_fetch_failed", f"{article_id}: {exc}", failed_stage="fetch", article_id=article_id) from None
        articles.append(article)
        trace.emit("fetch", "finished", "Article text extracted", article_id=article_id)
    return articles


async def summarize_articles(articles, summarizer, trace, model=None):
    async def summarize_one(article):
        context = {"article_id": article.id, "model": model}
        trace.emit("summary", "started", "Summarizing article", **context)
        try:
            text = await invoke_model(summarizer, chain_input(id=article.id, title=article.title, text=article.text))
            if not text.strip():
                raise ModelCallError("empty_output", "The model returned an empty summary. Retry or choose another summarizer.")
        except ModelCallError as exc:
            raise report_model_failure(trace, "summary", exc, **context) from None
        trace.emit("summary", "finished", "Summary ready", **context)
        return {"id": article.id, "summary": text}

    # The wrapper traces each real invocation. abatch returns results in input order.
    summaries = await RunnableLambda(summarize_one).abatch(
        articles, config={"max_concurrency": 4}, return_exceptions=True,
    )
    for summary in summaries:
        if isinstance(summary, BaseException):
            raise summary
    return summaries


async def evaluate_draft(draft, sources, evaluator, trace, *, attempt, model):
    payload = chain_input(draft=draft.model_dump(), sources=sources)
    context = {"attempt": attempt, "model": model}
    trace.emit("evaluator", "started", "Checking claims and citations", **context)
    for model_attempt in (1, 2):
        try:
            review = await invoke_model(evaluator, payload)
        except ModelCallError as exc:
            if model_attempt == 1 and exc.code in RETRYABLE_OUTPUT_CODES:
                trace.emit("evaluator", "retrying", f"{exc} Retrying once on the same draft.",
                           code=exc.code, model_attempt=model_attempt, **context)
                payload["format_retry"] = REVIEW_FORMAT_RETRY
                continue
            raise report_model_failure(trace, "evaluator", exc, model_attempt=model_attempt, **context) from None
        trace.emit("evaluator", "finished", "Approved" if review.verdict == "pass" else "Revision requested",
                   verdict=review.verdict, issues=[issue.model_dump() for issue in review.issues], **context)
        return review


async def write_and_review(articles, summaries, chains, trace):
    sources = [{"id": article.id, "title": article.title, "text": article.text} for article in articles]
    draft = None
    review = None
    for attempt in range(1, MAX_REVISIONS + 2):
        context = {"attempt": attempt, "model": chains.model_ids.get("writer")}
        trace.emit("writer", "started", "Writing first draft" if attempt == 1 else "Revising the draft", **context)
        try:
            draft = await invoke_model(chains.writer, chain_input(
                summaries=summaries,
                previous_draft=draft.model_dump() if draft else None,
                issues=[issue.model_dump() for issue in review.issues] if review else [],
                excerpts=relevant_excerpts(articles, review.issues) if review else [],
            ))
        except ModelCallError as exc:
            raise report_model_failure(trace, "writer", exc, **context) from None
        trace.emit("writer", "finished", "First draft ready" if attempt == 1 else "Draft revised", **context)

        review = await evaluate_draft(draft, sources, chains.evaluator, trace,
                                      attempt=attempt, model=chains.model_ids.get("evaluator"))
        if review.verdict == "pass":
            return draft, attempt

    raise RunError("review_failed", "The newsletter still needs changes after two revisions. Review the issues or try clearer source articles.",
                   failed_stage="evaluator", model=chains.model_ids.get("evaluator"),
                   attempt=MAX_REVISIONS + 1, issues=[issue.model_dump() for issue in review.issues])


async def generate_newsletter(urls, fetcher, chains, trace):
    # Keep prompt and completion content out of LangSmith even if tracing is enabled in the shell.
    with tracing_context(enabled=False):
        articles = await load_articles(urls, fetcher, trace)
        summaries = await summarize_articles(articles, chains.summarizer, trace, chains.model_ids.get("summary"))
        approved, attempt = await write_and_review(articles, summaries, chains, trace)
    return {**approved.model_dump(), "sources": [article.source_link() for article in articles]}, attempt
