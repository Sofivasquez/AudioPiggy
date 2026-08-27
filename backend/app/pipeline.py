"""Ensamblado del pipeline de voz en tiempo real con Pipecat.

Pipecat resuelve el streaming/turn-taking/barge-in que hace que la
charla se sienta natural; acá solo conectamos las piezas y le
enganchamos nuestras guardas de seguridad + RAG en el medio.

NOTA: Pipecat evoluciona rápido. Esto sigue el patrón estándar de sus
"quickstarts" (Pipeline + PipelineTask + PipelineRunner sobre un
transport WebRTC), pero conviene validar los imports contra la versión
de `pipecat-ai` fijada en requirements.txt antes de correr en
producción. La lógica que SÍ es autocontenida y está testeada sin
depender de Pipecat es la de app/safety.py, app/content/ y
app/llm_context.py — el "cerebro" del agente.
"""

import logging

from anthropic import Anthropic

from app.config import settings
from app.content.retriever import LessonRetriever
from app.llm_context import ConversationContext
from app.persona import GREETING, SESSION_GOODBYE, SESSION_WARNING
from app.safety import SessionTimer, check_llm_output, check_user_input

logger = logging.getLogger("audiopiggy.pipeline")


class CentiBrain:
    """La parte "pensante" del agente: dado lo que el chico dijo,
    devuelve el texto que Centi debe decir. No sabe nada de audio —
    eso lo resuelve el transport/STT/TTS de Pipecat alrededor de esto.
    """

    def __init__(self):
        self._client = Anthropic(api_key=settings.anthropic_api_key)
        self._retriever = LessonRetriever.from_directory(settings.lessons_dir)
        self._context = ConversationContext(retriever=self._retriever)
        self._timer = SessionTimer(
            max_minutes=settings.max_session_minutes,
            warning_seconds_left=settings.session_warning_seconds_left,
        )

    def reload_lessons(self) -> None:
        self._retriever.reload(settings.lessons_dir)

    def greeting(self) -> str:
        return GREETING

    def respond(self, user_text: str) -> tuple[str, bool]:
        """Devuelve (texto_a_decir, terminar_sesion)."""
        if self._timer.is_expired():
            return SESSION_GOODBYE, True

        input_check = check_user_input(user_text)
        if input_check.flagged:
            if input_check.needs_human_review:
                logger.warning("Sesión marcada para revisión humana: categoría=%s", input_check.category)
            self._context.add_user_turn(user_text)
            self._context.add_assistant_turn(input_check.canned_response)
            return input_check.canned_response, False

        self._context.add_user_turn(user_text)
        system_prompt, messages = self._context.build_messages(user_text)

        reply = self._call_llm(system_prompt, messages)

        output_check = check_llm_output(reply)
        if output_check.flagged:
            logger.warning("Salida del LLM filtrada por seguridad: categoría=%s", output_check.category)
            reply = output_check.canned_response

        self._context.add_assistant_turn(reply)

        if self._timer.should_warn():
            reply = f"{reply} {SESSION_WARNING}"

        return reply, False

    def _call_llm(self, system_prompt: str, messages: list[dict]) -> str:
        response = self._client.messages.create(
            model=settings.llm_model,
            max_tokens=settings.max_llm_output_tokens,
            temperature=settings.llm_temperature,
            system=system_prompt,
            messages=messages,
        )
        return "".join(block.text for block in response.content if block.type == "text").strip()


def build_voice_pipeline(room_url: str, room_token: str, brain: CentiBrain):
    """Arma el pipeline de Pipecat: transport WebRTC + VAD local +
    STT/TTS en streaming, con CentiBrain como "cerebro" conversacional
    en el medio. Se importa Pipecat acá adentro (en vez de arriba del
    módulo) para que el resto de la app funcione y sea testeable aunque
    `pipecat-ai` todavía no esté instalado/configurado.
    """
    from pipecat.audio.vad.silero import SileroVADAnalyzer
    from pipecat.frames.frames import TextFrame
    from pipecat.pipeline.pipeline import Pipeline
    from pipecat.pipeline.runner import PipelineRunner
    from pipecat.pipeline.task import PipelineParams, PipelineTask
    from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
    from pipecat.services.cartesia import CartesiaTTSService
    from pipecat.services.deepgram import DeepgramSTTService
    from pipecat.transports.services.daily import DailyParams, DailyTransport

    class CentiBrainProcessor(FrameProcessor):
        """Convierte texto reconocido por el STT en la respuesta de
        Centi, usando CentiBrain (persona + RAG + guardas de seguridad)
        en vez de un LLMService genérico de Pipecat."""

        async def process_frame(self, frame, direction: FrameDirection):
            await super().process_frame(frame, direction)
            if isinstance(frame, TextFrame) and direction == FrameDirection.DOWNSTREAM:
                reply_text, should_end = brain.respond(frame.text)
                await self.push_frame(TextFrame(reply_text))
                if should_end:
                    await self.push_frame(frame)  # deja seguir el frame para que el transport cierre
                return
            await self.push_frame(frame, direction)

    transport = DailyTransport(
        room_url,
        room_token,
        "Centi",
        DailyParams(
            audio_out_enabled=True,
            vad_analyzer=SileroVADAnalyzer(),
            vad_audio_passthrough=True,
        ),
    )

    stt = DeepgramSTTService(
        api_key=settings.deepgram_api_key,
        language=settings.stt_language,
        model=settings.stt_model,
    )

    tts = CartesiaTTSService(
        api_key=settings.cartesia_api_key,
        voice_id=settings.tts_voice_id,
    )

    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            CentiBrainProcessor(),
            tts,
            transport.output(),
        ]
    )

    return PipelineTask(pipeline, params=PipelineParams(allow_interruptions=True))


async def run_bot(room_url: str, room_token: str) -> None:
    """Punto de entrada para correr una sesión: `python -m app.bot`."""
    from pipecat.pipeline.runner import PipelineRunner

    brain = CentiBrain()
    task = build_voice_pipeline(room_url, room_token, brain)
    runner = PipelineRunner()
    await runner.run(task)
