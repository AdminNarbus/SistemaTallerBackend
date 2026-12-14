"""Helpers para locks distribuidos livianos sobre PostgreSQL."""
import logging
from typing import Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

LOCK_WHATSAPP_ALERTAS: Final[int] = 760010
LOCK_WHATSAPP_SOLICITUDES: Final[int] = 760011
LOCK_TELEGRAM_ALERTAS: Final[int] = 760012


async def try_advisory_xact_lock(db: AsyncSession, lock_id: int) -> bool:
    """
    Intenta adquirir un advisory lock transaccional en PostgreSQL.
    En dialectos distintos a PostgreSQL (ej. SQLite en tests) retorna True.
    """
    try:
        bind = db.get_bind()
        dialect_name = getattr(getattr(bind, "dialect", None), "name", None)
    except Exception:
        dialect_name = None

    if dialect_name and dialect_name != "postgresql":
        return True

    result = await db.execute(
        text("SELECT pg_try_advisory_xact_lock(:key)"),
        {"key": lock_id},
    )
    acquired = bool(result.scalar_one())
    if not acquired:
        logger.debug("[PG-LOCK] Lock %s ocupado por otro worker; ciclo omitido.", lock_id)
    return acquired
