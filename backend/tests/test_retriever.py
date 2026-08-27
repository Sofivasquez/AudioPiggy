from pathlib import Path

from app.content.loader import load_lessons
from app.content.retriever import LessonRetriever


def test_load_lessons_reads_sample_content():
    lessons_dir = Path(__file__).resolve().parent.parent / "app" / "content" / "lessons"
    chunks = load_lessons(lessons_dir)
    assert len(chunks) > 0
    assert any("ahorr" in c.text.lower() for c in chunks)


def test_retriever_finds_relevant_lesson_for_query():
    lessons_dir = Path(__file__).resolve().parent.parent / "app" / "content" / "lessons"
    retriever = LessonRetriever.from_directory(lessons_dir)

    result = retriever.retrieve("¿cómo puedo ahorrar mi mesada?", top_k=2)
    assert "ahorr" in result.lower()


def test_retriever_returns_empty_for_empty_index():
    retriever = LessonRetriever(chunks=[])
    assert retriever.retrieve("cualquier cosa") == ""


def test_retriever_stops_adding_fragments_once_budget_is_exceeded():
    lessons_dir = Path(__file__).resolve().parent.parent / "app" / "content" / "lessons"
    chunk_texts = {c.text for c in load_lessons(lessons_dir)}
    retriever = LessonRetriever.from_directory(lessons_dir)

    # max_chars más chico que el primer fragmento relevante: se debe
    # devolver ese único fragmento (nunca vacío) pero no agregar un
    # segundo fragmento sobre el presupuesto.
    result = retriever.retrieve("necesidad o deseo, ahorro y metas", top_k=2, max_chars=80)
    assert result != ""
    assert result in chunk_texts  # coincide con un único fragmento, no dos concatenados
