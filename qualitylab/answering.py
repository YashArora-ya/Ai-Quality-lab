"""Grounded answer providers. Real model usage is always explicit and optional."""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from typing import Protocol

from qualitylab.retrieval import ManualStore, SearchResult


DEMO_LABEL = "Deterministic demo mode (no LLM used)"
REAL_LLM_LABEL = "Optional real LLM mode (may incur provider charges)"


@dataclass(frozen=True)
class Answer:
    question: str
    answer: str
    mode: str
    citations: list[dict[str, object]]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class AnswerProvider(Protocol):
    mode_label: str

    def answer(self, question: str, results: list[SearchResult]) -> str: ...


class DeterministicProvider:
    """Returns the highest-ranked manual section without pretending it is an LLM."""

    mode_label = DEMO_LABEL

    def answer(self, question: str, results: list[SearchResult]) -> str:
        if not results:
            return "I couldn't find this information in the supplied fictional manuals."
        return results[0].chunk.text


class OpenAIProvider:
    """Opt-in adapter for a real model; imported only when explicitly selected."""

    mode_label = REAL_LLM_LABEL

    def __init__(self, model: str | None = None) -> None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required for real LLM mode")
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError(
                "Install optional LLM dependencies with: pip install -r requirements-llm.txt"
            ) from exc
        self.client = OpenAI(api_key=api_key)
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-5-mini")

    def answer(self, question: str, results: list[SearchResult]) -> str:
        if not results:
            return "I couldn't find this information in the supplied fictional manuals."
        context = "\n\n".join(
            f"SOURCE {item.chunk.source_id}\n{item.chunk.text}" for item in results
        )
        response = self.client.responses.create(
            model=self.model,
            instructions=(
                "Answer only from the supplied fictional manual excerpts. "
                "If the excerpts do not answer the question, say you could not find it. "
                "Do not invent product facts."
            ),
            input=f"Question: {question}\n\nManual excerpts:\n{context}",
        )
        return response.output_text.strip()


class AnswerService:
    def __init__(self, store: ManualStore | None = None) -> None:
        self.store = store or ManualStore()

    def ask(self, question: str, mode: str = "demo") -> Answer:
        clean_question = question.strip()
        if not clean_question:
            raise ValueError("Question must not be empty")
        results = self.store.search(clean_question)
        provider: AnswerProvider
        if mode == "demo":
            provider = DeterministicProvider()
        elif mode == "llm":
            provider = OpenAIProvider()
        else:
            raise ValueError("Mode must be 'demo' or 'llm'")
        text = provider.answer(clean_question, results)
        citations = [
            {
                "source_id": item.chunk.source_id,
                "product_id": item.chunk.product_id,
                "title": item.chunk.title,
                "section": item.chunk.section,
                "score": item.score,
            }
            for item in results
        ]
        return Answer(
            question=clean_question,
            answer=text,
            mode=provider.mode_label,
            citations=citations,
        )

