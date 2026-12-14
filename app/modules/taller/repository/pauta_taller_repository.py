import logging
from datetime import datetime
from typing import List, Optional, Set
from sqlalchemy.ext.asyncio import AsyncSession


from app.modules.taller.models.pauta_taller import PautaTallerItem, TallerSolicitudPauta

logger = logging.getLogger(__name__)




class PautaTallerRepository:
    """Sub-repositorio cohesivo de Taller (pauta_taller_repository.py)."""

    async def get_pauta_items(self, db: AsyncSession) -> List[PautaTallerItem]:
        from app.modules.formularios.repository.pauta_repository import pauta_repository
        return await pauta_repository.get_pauta_items(db)

    async def get_pauta_items_by_ids(self, db: AsyncSession, item_ids: List[int]) -> Set[int]:
        from app.modules.formularios.repository.pauta_repository import pauta_repository
        return await pauta_repository.get_pauta_items_by_ids(db, item_ids)

    async def get_pauta_respuestas_by_solicitud(
        self, db: AsyncSession, solicitud_id: int
    ) -> List[TallerSolicitudPauta]:
        from app.modules.formularios.repository.pauta_repository import pauta_repository
        return await pauta_repository.get_pauta_respuestas_by_solicitud(db, solicitud_id)

    async def get_pauta_resumen(
        self, db: AsyncSession, solicitud_id: int
    ) -> tuple[int, List[dict]]:
        from app.modules.formularios.repository.pauta_repository import pauta_repository
        return await pauta_repository.get_pauta_resumen(db, solicitud_id)

    async def upsert_pauta_respuestas(
        self, db: AsyncSession, solicitud_id: int, respuestas: List[dict], mecanico_id: int, now: datetime
    ) -> None:
        from app.modules.formularios.repository.pauta_repository import pauta_repository
        result = await pauta_repository.upsert_pauta_respuestas(db, solicitud_id, respuestas, mecanico_id, now)
        await self.touch_fecha_actualizacion(db, solicitud_id, now)
        return result

    async def get_conteo_pauta_y_mecanico(
        self, db: AsyncSession, solicitud_id: int, mecanico_id: int
    ) -> tuple[int, int, Optional[str], bool]:
        from app.modules.formularios.repository.pauta_repository import pauta_repository
        return await pauta_repository.get_conteo_pauta_y_mecanico(db, solicitud_id, mecanico_id)

    def add_pauta_respuesta(self, db: AsyncSession, pauta_entry: TallerSolicitudPauta) -> None:
        db.add(pauta_entry)
