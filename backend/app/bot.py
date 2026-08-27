"""Punto de entrada para correr una sesión del bot de voz contra una
sala ya creada (ver POST /session/token en app/main.py).

Uso:
    python -m app.bot --room-url https://your-domain.daily.co/xxxx --token <token>
"""

import argparse
import asyncio

from app.pipeline import run_bot


def main() -> None:
    parser = argparse.ArgumentParser(description="Corre una sesión de Centi en una sala de voz")
    parser.add_argument("--room-url", required=True, help="URL de la sala de Daily")
    parser.add_argument("--token", default="", help="Token de acceso a la sala (opcional)")
    args = parser.parse_args()

    asyncio.run(run_bot(args.room_url, args.token))


if __name__ == "__main__":
    main()
