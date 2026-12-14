import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple
from sqlalchemy import select, update, delete, and_, or_, text, func
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy.orm import selectinload, joinedload, noload

from app.modules.auth.models.usuario import Usuario
from app.modules.buses.models.bus import Bus
from app.modules.taller.models.categoria_falla import CategoriaFalla
from app.modules.taller.models.falla_taller import FallaTaller
from app.modules.taller.models.taller_solicitud import TallerSolicitud
from app.modules.taller.models.taller_solicitud_detalle import TallerSolicitudDetalle
from app.modules.taller.models.taller_solicitud_mecanico import TallerSolicitudMecanico
from app.modules.taller.models.taller_solicitud_comentario import TallerSolicitudComentario
from app.modules.taller.models.taller_asignacion_falla import TallerAsignacionFalla
from app.modules.taller.models.pauta_taller import PautaTallerItem, TallerSolicitudPauta, TallerSolicitudPautaMecanico
from app.modules.taller.models.taller_solicitud_estadia import TallerSolicitudEstadia
from app.modules.taller.models.taller_solicitud_evidencia import TallerSolicitudEvidencia
from app.modules.taller.models.taller_falla_evento import TallerFallaEvento
from app.modules.taller.models.taller_falla_evento_mecanico import TallerFallaEventoMecanico
from app.modules.taller.models.taller_ubicacion import TallerResultadoUbicacion
from app.modules.taller.constants import DEFAULT_PAGE_SKIP, DEFAULT_PAGE_LIMIT

logger = logging.getLogger(__name__)


from app.modules.taller.utils import calcular_duracion_minutos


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
