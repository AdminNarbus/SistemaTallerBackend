"""
Script de saneamiento de datos para taller_solicitud_estadias:
Elimina estadías abiertas duplicadas espurias conservando únicamente la primera estadía
legítima abierta por solicitud y corrigiendo el numero_visita correlativo.
"""
import asyncio
import logging
import sys
from pathlib import Path
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


async def sanear_estadias_duplicadas(target_url: Optional[str] = None) -> None:
    resolved_url = target_url or settings.async_database_url
    host_info = resolved_url.split("@")[-1] if "@" in resolved_url else resolved_url
    logger.info("Iniciando saneamiento en: %s", host_info)
    engine = create_async_engine(resolved_url)
    sessionmaker = async_sessionmaker(bind=engine, class_=AsyncSession)

    async with sessionmaker() as session:
        # 1. Encontrar solicitudes con más de 1 estadía abierta (fecha_salida IS NULL)
        stmt_find = text("""
            SELECT solicitud_id, ARRAY_AGG(id ORDER BY id ASC) as ids
            FROM taller_solicitud_estadias
            WHERE fecha_salida IS NULL
            GROUP BY solicitud_id
            HAVING COUNT(*) > 1;
        """)
        res = await session.execute(stmt_find)
        rows = res.fetchall()
        logger.info("Solicitudes afectadas encontradas: %d", len(rows))

        for r in rows:
            solicitud_id = r.solicitud_id
            estadia_ids = r.ids
            # El primero es el legítimo
            id_mantener = estadia_ids[0]
            ids_eliminar = estadia_ids[1:]
            logger.info(
                "OT #%s: Mantener estadía ID %s, eliminando duplicados espurios IDs %s",
                solicitud_id,
                id_mantener,
                ids_eliminar,
            )

            await session.execute(
                text("DELETE FROM taller_solicitud_estadias WHERE id = ANY(:del_ids);"),
                {"del_ids": ids_eliminar}
            )

        # 2. Corregir correlativo numero_visita en caso de inconsistencias
        stmt_sols = text("SELECT DISTINCT solicitud_id FROM taller_solicitud_estadias ORDER BY solicitud_id ASC;")
        res_sols = await session.execute(stmt_sols)
        all_sols = [s[0] for s in res_sols.fetchall()]

        for s_id in all_sols:
            res_ests = await session.execute(
                text("SELECT id FROM taller_solicitud_estadias WHERE solicitud_id = :sid ORDER BY fecha_ingreso ASC, id ASC;"),
                {"sid": s_id}
            )
            est_rows = res_ests.fetchall()
            for idx, est_r in enumerate(est_rows, start=1):
                await session.execute(
                    text("UPDATE taller_solicitud_estadias SET numero_visita = :vis WHERE id = :eid AND numero_visita != :vis;"),
                    {"vis": idx, "eid": est_r[0]}
                )

        await session.commit()
        logger.info("Saneamiento completado con éxito.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(sanear_estadias_duplicadas())
