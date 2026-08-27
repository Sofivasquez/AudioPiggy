"""API de gestión: cargar contenido educativo y crear salas de sesión
de voz. El pipeline de voz en sí corre por separado (ver app/bot.py),
disparado una vez que hay una sala de Daily creada.
"""

import logging

import httpx
from fastapi import FastAPI, HTTPException, UploadFile

from app.config import settings
from app.content.retriever import LessonRetriever

logger = logging.getLogger("audiopiggy.main")

app = FastAPI(title="AudioPiggy", description="Agente de voz de educación financiera para chicos")

_retriever = LessonRetriever.from_directory(settings.lessons_dir)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/content")
async def list_content():
    return {"lecciones": _retriever.lesson_titles()}


@app.post("/content/upload")
async def upload_content(file: UploadFile):
    """Sube una lección en texto plano/markdown para que Centi la use
    como base de sus charlas. La primera línea del archivo se toma
    como título de la lección."""
    if not file.filename or not file.filename.lower().endswith((".txt", ".md")):
        raise HTTPException(status_code=400, detail="Solo se aceptan archivos .txt o .md")

    settings.lessons_dir.mkdir(parents=True, exist_ok=True)
    destination = settings.lessons_dir / file.filename
    content = await file.read()
    destination.write_bytes(content)

    _retriever.reload(settings.lessons_dir)
    logger.info("Lección cargada: %s", destination)
    return {"status": "ok", "lecciones": _retriever.lesson_titles()}


@app.post("/session/token")
async def create_session():
    """Crea una sala de Daily (WebRTC) para una sesión de voz y
    devuelve la URL para unirse. El bot de voz se lanza por separado
    con `python -m app.bot --room-url <url>` apuntando a esa sala."""
    if not settings.daily_api_key:
        raise HTTPException(status_code=500, detail="Falta configurar DAILY_API_KEY")

    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.daily.co/v1/rooms",
            headers={"Authorization": f"Bearer {settings.daily_api_key}"},
            json={
                "properties": {
                    "exp": None,
                    "enable_chat": False,
                    "enable_recording": False,
                }
            },
            timeout=10,
        )
    if response.status_code >= 400:
        logger.error("Error creando sala de Daily: %s", response.text)
        raise HTTPException(status_code=502, detail="No se pudo crear la sala de voz")

    room = response.json()
    return {"room_url": room["url"], "room_name": room["name"]}
