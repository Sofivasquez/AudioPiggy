# AudioPiggy 🐷

Agente de voz para chicos (6-12 años) que da charlas **naturales** de
educación financiera, pensado para **costo mínimo por minuto** y con
guardas de **seguridad infantil** de por medio. El contenido que
aprenden los chicos se puede cargar como texto (lecciones cortas).

Ver el detalle de arquitectura y las decisiones de costo/seguridad en
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Estructura

```
backend/
  app/
    config.py       # toda la configuración (proveedores, límites, costos)
    persona.py       # "Centi", la alcancía: system prompt y tono
    safety.py         # guardas de seguridad infantil (corren gratis, en local)
    llm_context.py     # arma el prompt de cada turno (persona + RAG + historial)
    pipeline.py          # pipeline de voz en tiempo real (Pipecat)
    bot.py                 # entry point para correr una sesión de voz
    main.py                 # API: cargar contenido, crear sala de sesión
    content/
      loader.py             # lee lecciones .txt/.md y las parte en fragmentos
      retriever.py           # RAG local con BM25 (sin costo de API)
      lessons/                 # lecciones de ejemplo (ahorro, necesidad vs deseo)
  tests/               # tests de safety.py y retriever.py (no requieren API keys)
docs/
  ARCHITECTURE.md    # por qué esta arquitectura, cómo se minimiza el costo, seguridad
```

## Cómo se resuelve cada requisito

- **Charla natural, tiempo real**: pipeline con VAD (detección de
  turno) + STT/TTS en streaming sobre Pipecat, que maneja el barge-in
  (el chico puede interrumpir a Centi como en una charla real).
- **Costo mínimo por minuto**: VAD local gratis, Claude Haiku (no
  Sonnet/Opus), respuestas cortas por diseño, RAG con BM25 local (sin
  API de embeddings), y límite de duración de sesión. Detalle completo
  en `docs/ARCHITECTURE.md`.
- **Cargar contenido de texto**: `POST /content/upload` (o copiar un
  `.txt`/`.md` a `backend/app/content/lessons/`) — el agente ancla sus
  respuestas en ese material vía retrieval.
- **Amigable para chicos**: persona "Centi" en `app/persona.py`, con
  tono cálido, frases cortas, y preguntas para mantener la charla
  fluida.
- **Seguridad**: `app/safety.py` filtra tanto lo que dice el chico como
  lo que genera el LLM contra categorías sensibles (autolesión, abuso,
  violencia, contenido sexual, drogas, datos personales, dinero/cuentas
  reales) y responde con frases ya escritas que invitan a hablar con un
  adulto de confianza — sin necesidad de llamar al LLM para eso.

## Quickstart

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# completar ANTHROPIC_API_KEY, DEEPGRAM_API_KEY, CARTESIA_API_KEY, DAILY_API_KEY

# correr los tests (no requieren API keys, prueban seguridad + retrieval)
pytest tests/ -v

# levantar la API de gestión (cargar contenido / crear sesión)
uvicorn app.main:app --reload

# en otra terminal, una vez que /session/token te dio una room_url:
python -m app.bot --room-url <room_url> --token <token>
```

## Estado del proyecto

Este es un MVP: el "cerebro" del agente (persona, RAG sobre contenido
cargado, y las guardas de seguridad) está completo y testeado sin
depender de servicios externos. El ensamblado del pipeline de voz usa
Pipecat siguiendo su patrón estándar, pero conviene validarlo contra la
versión de `pipecat-ai` instalada antes de un despliegue real. Ver
"Qué falta para producción" en `docs/ARCHITECTURE.md`.
