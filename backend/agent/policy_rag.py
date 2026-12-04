"""BM25 Policy RAG over corporate procurement, AP SOP, and ICFR GL frameworks."""

from __future__ import annotations

import re
from pathlib import Path
from rank_bm25 import BM25Okapi

from backend.config import POLICIES_DIR


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class PolicyKnowledgeBase:
    """Indexes internal audit SOP markdown sections for grounded policy citations."""

    def __init__(self, policies_dir: Path | None = None):
        self.policies_dir = policies_dir or POLICIES_DIR
        self.chunks: list[dict] = []
        self._bm25: BM25Okapi | None = None
        self._load_policies()

    def _load_policies(self) -> None:
        if not self.policies_dir.exists():
            return
        for md_file in sorted(self.policies_dir.glob("*.md")):
            text = md_file.read_text(encoding="utf-8")
            lines = text.splitlines()
            doc_title = lines[0].lstrip("# ").strip() if lines else md_file.stem
            current_section = "Overview"
            buffer: list[str] = []

            for line in lines[1:]:
                if line.startswith("## "):
                    if buffer:
                        self._add_chunk(md_file.name, doc_title, current_section, "\n".join(buffer).strip())
                    current_section = line.lstrip("# ").strip()
                    buffer = []
                else:
                    buffer.append(line)
            if buffer:
                self._add_chunk(md_file.name, doc_title, current_section, "\n".join(buffer).strip())

        if self.chunks:
            corpus = [_tokenize(f"{c['doc_title']} {c['section']} {c['content']}") for c in self.chunks]
            self._bm25 = BM25Okapi(corpus)

    def _add_chunk(self, source_file: str, doc_title: str, section: str, content: str) -> None:
        if not content:
            return
        self.chunks.append({
            "source_file": source_file,
            "doc_title": doc_title,
            "section": section,
            "content": content,
        })

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        if not self.chunks or self._bm25 is None:
            return []
        tokens = _tokenize(query)
        if not tokens:
            return self.chunks[:top_k]
        scores = self._bm25.get_scores(tokens)
        ranked = sorted(
            zip(scores, self.chunks),
            key=lambda x: x[0],
            reverse=True,
        )
        return [
            {**chunk, "score": round(float(score), 3)}
            for score, chunk in ranked[:top_k]
        ]
