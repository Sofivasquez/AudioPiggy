"""Retrieval (RAG) sobre el contenido cargado, usando BM25 local
(rank_bm25) en vez de una API de embeddings pagada.

Para lecciones cortas de educación financiera esto alcanza de sobra y
evita una llamada de red por turno de charla — una de las decisiones
clave para mantener el costo por minuto bajo (ver docs/ARCHITECTURE.md).
"""

import re
from pathlib import Path

from rank_bm25 import BM25Okapi

from app.content.loader import Chunk, load_lessons

_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


class LessonRetriever:
    def __init__(self, chunks: list[Chunk] | None = None):
        self._chunks: list[Chunk] = chunks or []
        self._bm25: BM25Okapi | None = None
        self._rebuild_index()

    def _rebuild_index(self) -> None:
        if not self._chunks:
            self._bm25 = None
            return
        tokenized = [_tokenize(c.text) for c in self._chunks]
        self._bm25 = BM25Okapi(tokenized)

    @classmethod
    def from_directory(cls, lessons_dir: Path) -> "LessonRetriever":
        return cls(load_lessons(lessons_dir))

    def reload(self, lessons_dir: Path) -> None:
        """Reindexar después de que se cargó contenido nuevo."""
        self._chunks = load_lessons(lessons_dir)
        self._rebuild_index()

    def lesson_titles(self) -> list[str]:
        seen: list[str] = []
        for chunk in self._chunks:
            if chunk.lesson_title not in seen:
                seen.append(chunk.lesson_title)
        return seen

    def retrieve(self, query: str, top_k: int = 2, max_chars: int = 600) -> str:
        """Devuelve hasta top_k fragmentos relevantes, concatenados y
        recortados a max_chars (para no inflar el prompt del LLM)."""
        if not self._bm25 or not query.strip():
            return ""

        scores = self._bm25.get_scores(_tokenize(query))
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

        selected: list[str] = []
        total_len = 0
        for idx in ranked[:top_k]:
            if scores[idx] <= 0:
                break
            fragment = self._chunks[idx].text
            if total_len + len(fragment) > max_chars and selected:
                break
            selected.append(fragment)
            total_len += len(fragment)

        return "\n".join(selected)
