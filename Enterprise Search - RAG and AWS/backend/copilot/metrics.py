"""RAGAS 0.2.15 adapters. Keep the judge's explanations alongside its real scores."""

from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import (
    AnswerCorrectness,
    Faithfulness,
    LLMContextPrecisionWithReference,
    LLMContextRecall,
    ResponseRelevancy,
)
from ragas.run_config import RunConfig

from . import config as c
from .models import chat, embeddings


# These hooks in the pinned RAGAS version receive the decoded judge verdicts.
# Always delegate scoring to the library. Showing reasons costs no extra LLM calls.
class EvidenceSupport(Faithfulness):
    def _compute_score(self, answers):
        self.details = [s.model_dump() for s in answers.statements]
        return super()._compute_score(answers)


class ReferenceCoverage(LLMContextRecall):
    def _compute_score(self, responses):
        self.details = [item.model_dump() for item in responses]
        return super()._compute_score(responses)


class RankedEvidence(LLMContextPrecisionWithReference):
    def _calculate_average_precision(self, verifications):
        self.details = [item.model_dump() for item in verifications]
        return super()._calculate_average_precision(verifications)


class QuestionSimilarity(ResponseRelevancy):
    def _calculate_score(self, answers, row):
        self.details = [item.model_dump() for item in answers]
        return super()._calculate_score(answers, row)


class ReferenceAgreement(AnswerCorrectness):
    def _compute_statement_presence(self, prediction):
        self.details = prediction.model_dump()
        return super()._compute_statement_presence(prediction)


def build_metrics(full=False):
    config = RunConfig(max_retries=2, timeout=90, max_wait=10)
    llm = LangchainLLMWrapper(chat(c.JUDGE), run_config=config)
    metrics = {
        "faithfulness": EvidenceSupport(llm=llm),
        "context_recall": ReferenceCoverage(llm=llm),
    }
    if full:
        vectors = LangchainEmbeddingsWrapper(embeddings(), run_config=config)
        metrics.update(
            answer_relevancy=QuestionSimilarity(llm=llm, embeddings=vectors),
            answer_correctness=ReferenceAgreement(llm=llm, embeddings=vectors),
            context_precision=RankedEvidence(llm=llm),
        )
    for metric in metrics.values():
        metric.init(config)
    return metrics
