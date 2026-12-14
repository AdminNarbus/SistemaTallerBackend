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


class EstadiasTallerRepository:
    """Sub-repositorio cohesivo de Taller (estadias_repository.py)."""

    async def get_bus_id_by_n_bus(self, db: AsyncSession, n_bus: str) -> Optional[int]:
        clean_nb = str(n_bus).strip()
        stmt = select(Bus.id).where(Bus.n_bus == clean_nb)
        res = await db.execute(stmt)
        return res.scalar_one_or_none()

    async def get_bus_info_by_n_bus(self, db: AsyncSession, n_bus: str) -> Optional[tuple[int, Optional[str]]]:
        """Recupera id y patente del bus consultando directamente la base de datos."""
        clean_nb = str(n_bus).strip()
        stmt = select(Bus.id, Bus.patente).where(Bus.n_bus == clean_nb)
        res = await db.execute(stmt)
        row = res.first()
        if row:
            return (row[0], row[1])
        return None

    async def get_bus_by_id(self, db: AsyncSession, bus_id: int) -> Optional[Bus]:
        return await db.get(Bus, bus_id)

    async def vincular_solicitudes_sin_bus(self, db: AsyncSession, bus: Bus) -> None:
        """Vincula registros por número normalizado sin tocar vínculos existentes."""
        if not bus.n_bus:
            return
        await db.execute(
            update(TallerSolicitud).where(
                TallerSolicitud.bus_id.is_(None),
                func.lower(func.trim(TallerSolicitud.n_bus)) == bus.n_bus.strip().lower(),
            ).values(bus_id=bus.id)
        )

    async def tiene_estadia_abierta_bus(self, db: AsyncSession, bus_id: int) -> bool:
        consulta = select(TallerSolicitudEstadia.id).join(TallerSolicitud).where(
            TallerSolicitud.bus_id == bus_id,
            TallerSolicitudEstadia.fecha_salida.is_(None),
        ).limit(1)
        return await db.scalar(consulta) is not None

    async def lock_bus_cycle(
        self, db: AsyncSession, bus_id: Optional[int], n_bus: Optional[str]
    ) -> None:
        """Serializa cambios de ciclo de vida para una misma identidad de bus."""
        if not (db.bind and db.bind.dialect.name == "postgresql"):
            return
        if bus_id is not None:
            advisory_key = f"bus:{bus_id}"
        elif n_bus:
            advisory_key = f"nbus:{n_bus.strip().lower()}"
        else:
            return
        await db.execute(
            text(
                "SELECT pg_advisory_xact_lock("
                "hashtextextended(CAST(:advisory_key AS text), 0))"
            ),
            {"advisory_key": advisory_key},
        )

    def add_estadia(self, db: AsyncSession, estadia: TallerSolicitudEstadia) -> None:
        db.add(estadia)

    async def get_estadias_by_solicitud(
        self, db: AsyncSession, solicitud_id: int
    ) -> List[TallerSolicitudEstadia]:
        stmt = (
            select(TallerSolicitudEstadia)
            .where(TallerSolicitudEstadia.solicitud_id == solicitud_id)
            .order_by(TallerSolicitudEstadia.numero_visita.asc(), TallerSolicitudEstadia.id.asc())
        )
        res = await db.execute(stmt)
        return list(res.scalars().all())

    async def get_ultima_estadia_abierta(
        self, db: AsyncSession, solicitud_id: int
    ) -> Optional[TallerSolicitudEstadia]:
        stmt = (
            select(TallerSolicitudEstadia)
            .options(noload(TallerSolicitudEstadia.solicitud))
            .where(
                and_(
                    TallerSolicitudEstadia.solicitud_id == solicitud_id,
                    TallerSolicitudEstadia.fecha_salida.is_(None),
                )
            )
            .order_by(TallerSolicitudEstadia.id.desc())
            .limit(1)
        )
        res = await db.execute(stmt)
        return res.scalar_one_or_none()

    async def get_info_estadia_para_ingreso(
        self, db: AsyncSession, solicitud_id: int
    ) -> Tuple[Optional[TallerSolicitudEstadia], int]:
        """
        Retorna en 1 sola consulta SQL: (estadia_abierta_si_existe, conteo_total_estadias)
        evitando hacer 2 viajes de red secuenciales a la base de datos remota.
        """
        stmt = (
            select(TallerSolicitudEstadia)
            .options(noload(TallerSolicitudEstadia.solicitud))
            .where(TallerSolicitudEstadia.solicitud_id == solicitud_id)
            .order_by(TallerSolicitudEstadia.id.desc())
        )
        res = await db.execute(stmt)
        estadias = list(res.scalars().all())
        abierta = next((e for e in estadias if e.fecha_salida is None), None)
        return abierta, max((e.numero_visita for e in estadias), default=0)

    async def get_conteo_estadias(self, db: AsyncSession, solicitud_id: int) -> int:
        stmt = select(func.count(TallerSolicitudEstadia.id)).where(
            TallerSolicitudEstadia.solicitud_id == solicitud_id
        )
        res = await db.execute(stmt)
        return res.scalar() or 0
