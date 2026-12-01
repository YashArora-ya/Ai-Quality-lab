"""Small, dependency-free retrieval over the bundled fictional manuals."""

from __future__ import annotations

import re
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path


TOKEN_RE = re.compile(r"[a-z0-9_]+")
HEADING_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)
PRODUCT_RE = re.compile(r"Product ID:\s*`([^`]+)`")
STOP_WORDS = {
    "a", "an", "and", "are", "can", "do", "for", "how", "i", "if", "in",
    "is", "it", "may", "my", "of", "on", "should", "the", "to", "what",
}


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def _tokens(value: str) -> set[str]:
    return {token for token in TOKEN_RE.findall(value.lower()) if token not in STOP_WORDS}


@dataclass(frozen=True)
class ManualChunk:
    source_id: str
    product_id: str
    title: str
    section: str
    text: str


@dataclass(frozen=True)
class SearchResult:
    chunk: ManualChunk
    score: float


class ManualStore:
    """Loads Markdown manuals and ranks their sections with token overlap."""

    def __init__(self, manuals_dir: Path | None = None) -> None:
        default_dir = Path(str(files("qualitylab").joinpath("data/manuals")))
        self.manuals_dir = manuals_dir or default_dir
        self.chunks = self._load_chunks()
        self.product_ids = {chunk.product_id for chunk in self.chunks}

    def _load_chunks(self) -> list[ManualChunk]:
        chunks: list[ManualChunk] = []
        for path in sorted(self.manuals_dir.glob("*.md")):
            content = path.read_text(encoding="utf-8")
            title = content.splitlines()[0].removeprefix("# ").strip()
            product_match = PRODUCT_RE.search(content)
            if not product_match:
                raise ValueError(f"Manual {path} is missing a Product ID")
            product_id = product_match.group(1)
            headings = list(HEADING_RE.finditer(content))
            for index, match in enumerate(headings):
                section = match.group(1).strip()
                end = headings[index + 1].start() if index + 1 < len(headings) else len(content)
                body = content[match.end():end].strip()
                chunks.append(
                    ManualChunk(
                        source_id=f"{product_id}#{_slug(section)}",
                        product_id=product_id,
                        title=title,
                        section=section,
                        text=body,
                    )
                )
        if not chunks:
            raise ValueError(f"No manuals found in {self.manuals_dir}")
        return chunks

    def list_manuals(self) -> list[dict[str, str]]:
        manuals: dict[str, str] = {}
        for chunk in self.chunks:
            manuals[chunk.product_id] = chunk.title
        return [
            {"product_id": product_id, "title": title, "kind": "fictional demo manual"}
            for product_id, title in sorted(manuals.items())
        ]

    def search(self, question: str, limit: int = 3) -> list[SearchResult]:
        query_tokens = _tokens(question)
        mentioned_ids = query_tokens & self.product_ids
        # An explicit but unknown demo product should not borrow facts from another product.
        unknown_demo_ids = {token for token in query_tokens if token.startswith("demo_")} - self.product_ids
        if unknown_demo_ids:
            return []

        results: list[SearchResult] = []
        for chunk in self.chunks:
            if mentioned_ids and chunk.product_id not in mentioned_ids:
                continue
            haystack = _tokens(f"{chunk.product_id} {chunk.title} {chunk.section} {chunk.text}")
            overlap = query_tokens & haystack
            score = len(overlap) / max(len(query_tokens), 1)
            if chunk.product_id in query_tokens:
                score += 0.35
            if score >= 0.20:
                results.append(SearchResult(chunk=chunk, score=round(score, 4)))
        return sorted(results, key=lambda item: (-item.score, item.chunk.source_id))[:limit]

