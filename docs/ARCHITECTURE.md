# Arquitectura de AudioPiggy

AudioPiggy es un agente de voz para chicos (6-12 años) que da charlas
naturales de educación financiera, con contenido cargable por texto y
foco en costo mínimo por minuto y seguridad infantil.

## Por qué esta arquitectura

Una charla de voz "natural" en tiempo real necesita 4 piezas que se
turnan a hablar sin pausas largas: detección de turno (VAD),
voz-a-texto (STT), el modelo que piensa la respuesta (LLM), y
texto-a-voz (TTS). Se arma con **Pipecat** (`pipecat-ai`, MIT license)
porque ya resuelve el streaming, el barge-in (que el chico pueda
interrumpir al agente) y el orden de frames — construir eso a mano es
meses de trabajo y es exactamente el problema que hace que una charla
"se sienta" natural o robótica.

```
Micrófono → VAD (Silero, local/gratis)
          → STT streaming (Deepgram Nova)
          → [Safety Guard: input] → RAG sobre contenido cargado
          → LLM (Claude Haiku 4.5)
          → [Safety Guard: output]
          → TTS streaming (Cartesia Sonic)
          → Parlante
```

Cada pieza es intercambiable por variables de entorno (`app/config.py`)
sin tocar el pipeline — si mañana conviene otro proveedor de STT/TTS,
es un cambio de config, no de arquitectura.

## Cómo se minimiza el costo por minuto

1. **VAD local (Silero, gratis, corre on-device):** el STT/TTS pagos
   solo se activan cuando hay voz real, no todo el tiempo del stream.
2. **Claude Haiku 4.5**, no Sonnet/Opus: para charlas cortas y guiadas
   por un system prompt + contenido de la lección, Haiku alcanza y es
   la opción más barata/rápida de la familia Claude.
3. **Respuestas cortas por diseño** (`MAX_LLM_TOKENS` bajo en
   `config.py`, y el propio persona prompt pide 2-3 frases): esto no es
   solo ahorro — para un chico de 8 años, respuestas largas son
   *peores* pedagógicamente. Menos tokens de salida = menos texto que
   sintetizar en TTS = menos costo en las dos puntas del pipeline a la
   vez.
4. **RAG sin API de embeddings:** `app/content/retriever.py` usa
   BM25 (`rank_bm25`, local, gratis) sobre el contenido cargado en vez
   de un servicio de embeddings pagado. Para lecciones cortas de texto
   educativo alcanza de sobra y elimina una llamada de red por turno.
5. **Guardas de seguridad que cortan *antes* del LLM:** si el input
   del chico dispara una categoría sensible (ver abajo), se responde
   con una frase ya escrita (canned response) sin llamar al LLM ni
   pagar esa síntesis — más rápido, más seguro y más barato.
6. **Límite de duración de sesión** (`MAX_SESSION_MINUTES`): además de
   ser bueno para la atención de un chico, pone un techo duro al gasto
   por sesión.

## Contenido cargable

`app/content/loader.py` lee archivos de texto (`.txt`/`.md`) de
`app/content/lessons/`, los parte en fragmentos cortos, y
`app/content/retriever.py` recupera los 1-2 fragmentos más relevantes
al turno actual de la charla para inyectarlos en el prompt del LLM.
Así el agente **no inventa** — cuando hay una lección cargada sobre el
tema, la respuesta se ancla en ese texto. Subir contenido nuevo es
`POST /content/upload` (ver `app/main.py`) o simplemente copiar un
`.txt` a esa carpeta y reindexar.

## Seguridad infantil (`app/safety.py`)

Dos guardas, ambas corren *localmente* (sin costo de red):

- **`check_user_input`**: escanea lo que dijo el chico contra patrones
  de categorías sensibles (autolesión, abuso, violencia, contenido
  sexual, drogas, datos personales). Si dispara, se devuelve una
  respuesta cálida ya escrita que invita a hablar con un adulto de
  confianza, y la sesión queda marcada para revisión — nunca se manda
  ese texto al LLM.
- **`check_llm_output`**: defensa en profundidad — escanea también lo
  que el LLM generó antes de mandarlo a TTS, por si el modelo se
  desvía a pesar del system prompt.

Reglas duras en el persona (`app/persona.py`): nunca pedir ni repetir
datos personales (nombre completo, dirección, colegio, teléfono);
nunca hablar de cuentas bancarias reales, inversiones, cripto o
préstamos (se redirige a "eso lo explica un adulto de confianza");
nunca tono de miedo o violencia. Estas reglas están pensadas en la
línea de COPPA: no se recolecta ni almacena PII de menores, y las
transcripciones de sesión deberían tratarse como datos sensibles
(retención mínima, acceso solo para el padre/tutor).

## Qué falta para producción

Este MVP deja resueltos el pipeline, el RAG y las guardas de
seguridad, que son el corazón del producto. Para producción real
faltaría: autenticación de padres/tutores, panel de control de
sesiones, almacenamiento cifrado de transcripciones, rate-limiting por
usuario, y validar el pipeline de Pipecat contra la versión exacta de
sus servicios (`pipecat-ai`) al momento de instalar, porque es un
framework que evoluciona rápido.
