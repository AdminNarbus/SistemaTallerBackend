#!/usr/bin/env python
"""
Script standalone para mantener despierta la base de datos serverless de Neon (keep-alive).
Emite un pulso 'SELECT 1' cada 3 minutos (180 segundos) para evitar que el cómputo
serverless de Neon se suspenda por inactividad (timeout de 5 min).

Uso:
    python scripts/neon_keepalive.py
"""
import asyncio
import logging
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
logger = logging.getLogger(__name__)

INTERVAL_SECONDS = 180  # 3 minutos


async def run_keepalive() -> None:
    logger.info("NARBUS TALLER - KEEPALIVE STANDALONE PARA NEON POSTGRESQL")
    logger.info("Intervalo de pulso: %d segundos (3 minutos)", INTERVAL_SECONDS)
    logger.info("Objetivo: Prevenir cold-start de 3s por suspensión de cómputo")

    database_url = settings.async_database_url
    if not database_url:
        raise RuntimeError("DATABASE_URL no está configurada en .env")

    engine = create_async_engine(
        database_url,
        pool_pre_ping=False,
        pool_recycle=300,
    )

    try:
        t0 = time.perf_counter()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        rtt_ms = (time.perf_counter() - t0) * 1000
        logger.info("[INICIO] Conexión establecida | RTT inicial=%.1f ms", rtt_ms)

        while True:
            await asyncio.sleep(INTERVAL_SECONDS)
            t0 = time.perf_counter()
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            rtt_ms = (time.perf_counter() - t0) * 1000
            logger.info("[PULSO] Neon activo (24/7 caliente) | RTT=%.1f ms", rtt_ms)

    except asyncio.CancelledError:
        logger.info("Deteniendo bucle de keepalive...")
    except KeyboardInterrupt:
        logger.info("Detenido por el usuario.")
    except Exception as exc:
        logger.error("Fallo en conexión a Neon: %s", exc)
    finally:
        await engine.dispose()
        logger.info("Motor desconectado.")


if __name__ == "__main__":
    try:
        asyncio.run(run_keepalive())
    except KeyboardInterrupt:
        pass
