"""Arma los mensajes que se le mandan al LLM en cada turno: persona +
contenido recuperado + historial acotado.

El historial se recorta a max_history_turns a propósito: menos tokens
de entrada = respuestas más rápidas y más baratas, y en una charla de
voz con un chico no hace falta memoria larga, hace falta fluidez.
"""

from dataclasses import dataclass, field

from app.config import settings
from app.content.retriever import LessonRetriever
from app.persona import build_system_prompt


@dataclass
class Turn:
    role: str  # "user" | "assistant"
    text: str


@dataclass
class ConversationContext:
    retriever: LessonRetriever
    history: list[Turn] = field(default_factory=list)

    def add_user_turn(self, text: str) -> None:
        self.history.append(Turn("user", text))
        self._trim()

    def add_assistant_turn(self, text: str) -> None:
        self.history.append(Turn("assistant", text))
        self._trim()

    def _trim(self) -> None:
        max_messages = settings.max_history_turns * 2
        if len(self.history) > max_messages:
            self.history = self.history[-max_messages:]

    def build_messages(self, user_text: str) -> tuple[str, list[dict]]:
        """Devuelve (system_prompt, messages) listos para la API de
        Anthropic, con el contenido de lección relevante ya inyectado."""
        retrieved = self.retriever.retrieve(
            user_text,
            top_k=settings.retrieval_top_k,
            max_chars=settings.max_context_chars,
        )
        system_prompt = build_system_prompt(retrieved)

        messages = [{"role": t.role, "content": t.text} for t in self.history]
        messages.append({"role": "user", "content": user_text})
        return system_prompt, messages
