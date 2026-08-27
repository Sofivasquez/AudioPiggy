"""Carga el contenido educativo (.txt / .md) y lo parte en fragmentos
cortos para que el retriever pueda encontrar el más relevante a cada
turno de la charla.

Se usa partición simple por párrafo/tamaño en vez de un chunker
sofisticado a propósito: el contenido son lecciones cortas para
chicos, no documentos largos, así que no hace falta más.
"""

from dataclasses import dataclass
from pathlib import Path

MAX_WORDS_PER_CHUNK = 90


@dataclass
class Chunk:
    lesson_title: str
    text: str
    source_path: str


def _split_into_chunks(text: str) -> list[str]:
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    for paragraph in paragraphs:
        words = paragraph.split()
        if len(words) <= MAX_WORDS_PER_CHUNK:
            chunks.append(paragraph)
            continue
        for i in range(0, len(words), MAX_WORDS_PER_CHUNK):
            chunks.append(" ".join(words[i : i + MAX_WORDS_PER_CHUNK]))
    return chunks


def load_lessons(lessons_dir: Path) -> list[Chunk]:
    """Lee todos los .txt/.md de lessons_dir y devuelve la lista de
    fragmentos. La primera línea de cada archivo se toma como título."""
    lessons_dir = Path(lessons_dir)
    if not lessons_dir.exists():
        return []

    chunks: list[Chunk] = []
    for path in sorted(lessons_dir.glob("*")):
        if path.suffix.lower() not in (".txt", ".md"):
            continue
        content = path.read_text(encoding="utf-8").strip()
        if not content:
            continue
        lines = content.split("\n", 1)
        title = lines[0].lstrip("#").strip()
        body = lines[1] if len(lines) > 1 else ""
        for fragment in _split_into_chunks(body or title):
            chunks.append(Chunk(lesson_title=title, text=fragment, source_path=str(path)))
    return chunks
