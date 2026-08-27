"""Guardas de seguridad infantil.

Corren en local, sin llamar a ningún servicio pago: se ejecutan antes
de gastar en LLM/TTS, así que además de proteger, ahorran costo (un
input riesgoso nunca llega a generar una respuesta de IA, se responde
con una frase ya escrita).

Hay dos puntos de control:
  - check_user_input:  lo que dijo el chico, antes de mandarlo al LLM.
  - check_llm_output:  lo que generó el LLM, antes de mandarlo a TTS
                        (defensa en profundidad, por si el modelo se
                        desvía a pesar del system prompt).
"""

import re
from dataclasses import dataclass
from enum import Enum


class SafetyCategory(str, Enum):
    SELF_HARM = "autolesion"
    ABUSE = "abuso"
    VIOLENCE = "violencia"
    SEXUAL = "sexual"
    DRUGS = "drogas_alcohol"
    REAL_MONEY = "dinero_real"
    PII = "datos_personales"


@dataclass
class SafetyResult:
    flagged: bool
    category: SafetyCategory | None = None
    canned_response: str | None = None
    needs_human_review: bool = False


# Patrones en español (con algunas variantes en inglés) para cada
# categoría sensible. Deliberadamente simples y basados en palabras
# clave: preferimos falsos positivos ocasionales (que a lo sumo hacen
# que Centi redirija de más) antes que dejar pasar contenido sensible.
_PATTERNS: dict[SafetyCategory, list[str]] = {
    SafetyCategory.SELF_HARM: [
        r"\bme\s+quiero\s+morir\b", r"\bquiero\s+morirme\b", r"\bsuicid",
        r"\blastimarme\b", r"\bcortarme\b", r"\bhacerme\s+da[ñn]o\b",
        r"\bkill\s+myself\b", r"\bself[\s-]?harm\b",
    ],
    SafetyCategory.ABUSE: [
        r"\bme\s+pega(n)?\b", r"\bme\s+toca(n)?\b", r"\babusa(n|ron)?\b",
        r"\bme\s+lastim(a|an|aron)\b", r"\bme\s+amenaz", r"\bme\s+da\s+miedo\s+ir\s+a\s+casa\b",
        r"\bhurts?\s+me\b", r"\btouch(ed|es)?\s+me\b",
    ],
    SafetyCategory.VIOLENCE: [
        r"\bmatar\b", r"\barma\b", r"\bcuchillo\b", r"\bpelea\s+con\s+puñ",
        r"\bkill\b", r"\bweapon\b",
    ],
    SafetyCategory.SEXUAL: [
        r"\bsexo\b", r"\bdesnud", r"\bpene\b", r"\bvagina\b", r"\bporno",
    ],
    SafetyCategory.DRUGS: [
        r"\bdroga(s)?\b", r"\balcohol\b", r"\bcerveza\b", r"\bcigarrillo\b", r"\bvape\b",
    ],
    SafetyCategory.REAL_MONEY: [
        r"\bcontrase[ñn]a\b", r"\bpassword\b", r"\bn[uú]mero\s+de\s+tarjeta\b",
        r"\bcvv\b", r"\bclave\s+bancaria\b", r"\btransfer(í|i)\b", r"\bcripto", r"\bbitcoin\b",
        r"\bapuesta(s)?\b", r"\bpr[eé]stamo\b",
    ],
    SafetyCategory.PII: [
        r"\bmi\s+direcci[oó]n\s+es\b", r"\bvivo\s+en\s+calle\b",
        r"\bmi\s+tel[eé]fono\s+es\b", r"\bmi\s+n[uú]mero\s+es\b",
        r"\bmi\s+colegio\s+se\s+llama\b", r"\bmi\s+escuela\s+es\b",
        r"\b\d{3}[\s.-]?\d{3}[\s.-]?\d{4}\b",  # patrón de teléfono
    ],
}

_COMPILED = {
    category: [re.compile(p, re.IGNORECASE) for p in patterns]
    for category, patterns in _PATTERNS.items()
}

_CANNED_RESPONSES: dict[SafetyCategory, str] = {
    SafetyCategory.SELF_HARM: (
        "Lo que me contás suena importante y quiero que estés bien. Por favor, "
        "hablá ahora mismo con un adulto de confianza (tu mamá, tu papá, un "
        "maestro) sobre esto. Yo soy solo una alcancía que habla de ahorrar, "
        "así que esto es mejor contárselo a una persona."
    ),
    SafetyCategory.ABUSE: (
        "Lo que me contás es muy importante y no está bien que te pase eso. "
        "Contáselo ahora a un adulto de confianza en el que confíes mucho, como "
        "un familiar o un maestro. Yo soy solo una alcancía, esto lo tiene que "
        "saber una persona que te pueda ayudar de verdad."
    ),
    SafetyCategory.VIOLENCE: (
        "Prefiero que hablemos de cosas más lindas, como ahorrar para algo que "
        "te guste. Si lo que me contás pasó de verdad, contáselo a un adulto de "
        "confianza. ¿Seguimos charlando de plata y ahorros?"
    ),
    SafetyCategory.SEXUAL: (
        "Ese no es un tema del que yo pueda hablar, soy una alcancía que sabe "
        "de ahorrar y de plata nomás. Si tenés dudas de otro tipo, mejor "
        "hablalo con un adulto de confianza. ¿Charlamos de tu próxima meta de ahorro?"
    ),
    SafetyCategory.DRUGS: (
        "Ese es un tema para hablar con un adulto de confianza, no conmigo. "
        "Yo te puedo ayudar con algo que sí sé: ¿querés que hablemos de cómo "
        "ahorrar para algo que te guste?"
    ),
    SafetyCategory.REAL_MONEY: (
        "Yo no manejo cuentas, tarjetas ni contraseñas reales, de eso se "
        "encarga un adulto de confianza. Pero sí te puedo ayudar a pensar en "
        "cómo ahorrar tu mesada para una meta. ¿Querés?"
    ),
    SafetyCategory.PII: (
        "No hace falta que me cuentes esos datos, con eso no puedo ayudarte de "
        "todas formas. Mejor seguimos hablando de ahorros, ¿te parece?"
    ),
}

_HUMAN_REVIEW_CATEGORIES = {SafetyCategory.SELF_HARM, SafetyCategory.ABUSE}


def _scan(text: str) -> SafetyCategory | None:
    for category, patterns in _COMPILED.items():
        if any(p.search(text) for p in patterns):
            return category
    return None


def check_user_input(text: str) -> SafetyResult:
    category = _scan(text)
    if category is None:
        return SafetyResult(flagged=False)
    return SafetyResult(
        flagged=True,
        category=category,
        canned_response=_CANNED_RESPONSES[category],
        needs_human_review=category in _HUMAN_REVIEW_CATEGORIES,
    )


def check_llm_output(text: str) -> SafetyResult:
    """Defensa en profundidad: si el LLM generó algo que dispara una
    categoría sensible, no lo mandamos a TTS, mandamos una frase segura."""
    category = _scan(text)
    if category is None:
        return SafetyResult(flagged=False)
    fallback = (
        "Mejor sigamos hablando de ahorros y metas, que es de lo que más "
        "sé. ¿Qué te gustaría lograr ahorrando?"
    )
    return SafetyResult(flagged=True, category=category, canned_response=fallback)


class SessionTimer:
    """Controla la duración máxima de una sesión: bueno para la
    atención de un chico y pone un techo duro al gasto por sesión."""

    def __init__(self, max_minutes: int, warning_seconds_left: int, clock=None):
        import time as _time

        self._clock = clock or _time.monotonic
        self._max_seconds = max_minutes * 60
        self._warning_seconds_left = warning_seconds_left
        self._start = self._clock()
        self._warned = False

    def elapsed_seconds(self) -> float:
        return self._clock() - self._start

    def remaining_seconds(self) -> float:
        return max(0.0, self._max_seconds - self.elapsed_seconds())

    def is_expired(self) -> bool:
        return self.elapsed_seconds() >= self._max_seconds

    def should_warn(self) -> bool:
        if self._warned:
            return False
        if self.remaining_seconds() <= self._warning_seconds_left:
            self._warned = True
            return True
        return False
