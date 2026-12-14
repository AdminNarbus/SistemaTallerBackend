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

_calcular_duracion_minutos = calcular_duracion_minutos


class CuadrillaTallerRepository:
    """Sub-repositorio cohesivo de Taller (cuadrilla_repository.py)."""

    async def get_presencias_activas_mecanicos(
        self, db: AsyncSession, solicitud_id: int, mecanicos_ids: List[int]
    ) -> Set[int]:
        """
        Obtiene en 1 sola consulta SQL el conjunto de IDs de mecánicos que ya tienen presencia activa en la solicitud.
        """
        if not mecanicos_ids:
            return set()
        stmt = select(TallerSolicitudMecanico.mecanico_id).where(
            and_(
                TallerSolicitudMecanico.solicitud_id == solicitud_id,
                TallerSolicitudMecanico.mecanico_id.in_(mecanicos_ids),
                TallerSolicitudMecanico.is_activo == True,
            )
        )
        res = await db.execute(stmt)
        return set(res.scalars().all())

    async def get_asignaciones_activas(
        self,
        db: AsyncSession,
        solicitud_id: int,
        detalles_ids: Optional[List[int]] = None,
        mecanicos_ids: Optional[List[int]] = None,
    ) -> List[TallerAsignacionFalla]:
        stmt = (
            select(TallerAsignacionFalla)
            .options(joinedload(TallerAsignacionFalla.mecanico))
            .where(
                and_(
                    TallerAsignacionFalla.solicitud_id == solicitud_id,
                    TallerAsignacionFalla.is_activo == True,
                )
            )
        )
        if detalles_ids:
            stmt = stmt.where(TallerAsignacionFalla.detalle_id.in_(detalles_ids))
        if mecanicos_ids:
            stmt = stmt.where(TallerAsignacionFalla.mecanico_id.in_(mecanicos_ids))
        res = await db.execute(stmt)
        return list(res.scalars().all())

    async def get_presencias_activas(
        self, db: AsyncSession, solicitud_id: int, mecanico_id: Optional[int] = None
    ) -> List[TallerSolicitudMecanico]:
        stmt = (
            select(TallerSolicitudMecanico)
            .options(joinedload(TallerSolicitudMecanico.mecanico))
            .where(
                and_(
                    TallerSolicitudMecanico.solicitud_id == solicitud_id,
                    TallerSolicitudMecanico.is_activo == True,
                )
            )
        )
        if mecanico_id:
            stmt = stmt.where(TallerSolicitudMecanico.mecanico_id == mecanico_id)
        res = await db.execute(stmt)
        return list(res.scalars().all())

    async def get_presencia_activa_individual(
        self, db: AsyncSession, solicitud_id: int, mecanico_id: int
    ) -> Optional[TallerSolicitudMecanico]:
        stmt = select(TallerSolicitudMecanico).where(
            and_(
                TallerSolicitudMecanico.solicitud_id == solicitud_id,
                TallerSolicitudMecanico.mecanico_id == mecanico_id,
                TallerSolicitudMecanico.is_activo == True,
            )
        )
        res = await db.execute(stmt)
        return res.scalar_one_or_none()

    async def get_asignaciones_activas_restantes(
        self, db: AsyncSession, solicitud_id: int, mecanicos_ids: Set[int], excluir_ids: Set[int]
    ) -> Set[int]:
        stmt = select(TallerAsignacionFalla.mecanico_id).where(
            and_(
                TallerAsignacionFalla.solicitud_id == solicitud_id,
                TallerAsignacionFalla.mecanico_id.in_(mecanicos_ids),
                TallerAsignacionFalla.is_activo == True,
                TallerAsignacionFalla.id.not_in(excluir_ids),
            )
        )
        res = await db.execute(stmt)
        return set(res.scalars().all())

    async def get_otras_asignaciones_activas(
        self, db: AsyncSession, solicitud_id: int, excluir_ids: Set[int]
    ) -> bool:
        stmt = select(TallerAsignacionFalla.id).where(
            and_(
                TallerAsignacionFalla.solicitud_id == solicitud_id,
                TallerAsignacionFalla.is_activo == True,
                TallerAsignacionFalla.id.not_in(excluir_ids),
            )
        )
        res = await db.execute(stmt)
        return bool(res.scalars().all())

    async def get_estado_cuadrilla_restante(
        self, db: AsyncSession, solicitud_id: int, mecanicos_ids: Set[int], excluir_ids: Set[int]
    ) -> Tuple[Set[int], bool]:
        """
        Consolida en 1 solo viaje de red (1 solo SELECT con dos columnas escalares/agregadas)
        el cálculo de mecánicos con otras fallas asignadas y si queda alguna otra asignación en la OT.
        """
        if not excluir_ids:
            return set(), True

        stmt = select(
            TallerAsignacionFalla.id,
            TallerAsignacionFalla.mecanico_id,
        ).where(
            and_(
                TallerAsignacionFalla.solicitud_id == solicitud_id,
                TallerAsignacionFalla.is_activo == True,
                TallerAsignacionFalla.id.not_in(excluir_ids),
            )
        )
        res = await db.execute(stmt)
        filas = res.all()
        quedan_asignaciones = len(filas) > 0
        mecs_con_restantes = {row[1] for row in filas if row[1] in mecanicos_ids}
        return mecs_con_restantes, quedan_asignaciones

    def add_mecanico(self, db: AsyncSession, mecanico_entry: TallerSolicitudMecanico) -> None:
        db.add(mecanico_entry)

    def add_asignacion_falla(self, db: AsyncSession, asignacion_entry: TallerAsignacionFalla) -> None:
        db.add(asignacion_entry)

    async def desactivar_mecanicos_activos(
        self, db: AsyncSession, solicitud_id: int, fecha_desasignacion: datetime, flush: bool = False
    ) -> List[TallerSolicitudMecanico]:
        """
        Método atómico de persistencia: Busca y desactiva todos los registros de presencia
        activa de mecánicos para la solicitud indicada. Por defecto no fuerza flush.
        """
        stmt = select(TallerSolicitudMecanico).where(
            and_(
                TallerSolicitudMecanico.solicitud_id == solicitud_id,
                TallerSolicitudMecanico.is_activo == True,
            )
        )
        res = await db.execute(stmt)
        mecs = list(res.scalars().all())
        for mec in mecs:
            mec.is_activo = False
            mec.fecha_desasignacion = fecha_desasignacion
            if mec.fecha_asignacion:
                mec.duracion_minutos = _calcular_duracion_minutos(mec.fecha_asignacion, fecha_desasignacion)
        if flush:
            await db.flush()
        return mecs

    async def desactivar_mecanicos_por_ids(
        self, db: AsyncSession, solicitud_id: int, mecanicos_ids: Set[int], fecha_desasignacion: datetime, flush: bool = False
    ) -> List[TallerSolicitudMecanico]:
        """
        Método atómico de persistencia: Desactiva mecánicos activos específicos por su mecanico_id.
        Por defecto no fuerza flush.
        """
        if not mecanicos_ids:
            return []
        stmt = select(TallerSolicitudMecanico).where(
            and_(
                TallerSolicitudMecanico.solicitud_id == solicitud_id,
                TallerSolicitudMecanico.mecanico_id.in_(mecanicos_ids),
                TallerSolicitudMecanico.is_activo == True,
            )
        )
        res = await db.execute(stmt)
        mecs = list(res.scalars().all())
        for mec in mecs:
            mec.is_activo = False
            mec.fecha_desasignacion = fecha_desasignacion
            if mec.fecha_asignacion:
                mec.duracion_minutos = _calcular_duracion_minutos(mec.fecha_asignacion, fecha_desasignacion)
        if flush:
            await db.flush()
        return mecs

    async def desactivar_asignaciones_por_mecanicos(
        self, db: AsyncSession, solicitud_id: int, mecanicos_ids: Set[int], fecha_desasignacion: datetime, flush: bool = False
    ) -> List[TallerAsignacionFalla]:
        """
        Método atómico de persistencia: Desactiva asignaciones activas de fallas para mecánicos específicos.
        """
        if not mecanicos_ids:
            return []
        stmt = select(TallerAsignacionFalla).where(
            and_(
                TallerAsignacionFalla.solicitud_id == solicitud_id,
                TallerAsignacionFalla.mecanico_id.in_(mecanicos_ids),
                TallerAsignacionFalla.is_activo == True,
            )
        )
        res = await db.execute(stmt)
        asigs = list(res.scalars().all())
        for a in asigs:
            a.is_activo = False
            a.fecha_desasignacion = fecha_desasignacion
            if a.fecha_asignacion:
                a.duracion_minutos = _calcular_duracion_minutos(a.fecha_asignacion, fecha_desasignacion)
        if flush:
            await db.flush()
        return asigs

    async def desactivar_todas_asignaciones_activas(
        self, db: AsyncSession, solicitud_id: int, fecha_desasignacion: datetime, flush: bool = False
    ) -> List[TallerAsignacionFalla]:
        """
        Método atómico de persistencia: Desactiva todas las asignaciones activas de fallas
        para la solicitud indicada. Por defecto no fuerza flush.
        """
        stmt = select(TallerAsignacionFalla).where(
            and_(
                TallerAsignacionFalla.solicitud_id == solicitud_id,
                TallerAsignacionFalla.is_activo == True,
            )
        )
        res = await db.execute(stmt)
        asigs = list(res.scalars().all())
        for a in asigs:
            a.is_activo = False
            a.fecha_desasignacion = fecha_desasignacion
            if a.fecha_asignacion:
                a.duracion_minutos = _calcular_duracion_minutos(a.fecha_asignacion, fecha_desasignacion)
        if flush:
            await db.flush()
        return asigs

    async def desactivar_cuadrilla_y_asignaciones_completas(
        self, db: AsyncSession, solicitud_id: int, fecha_desasignacion: datetime
    ) -> tuple[List[TallerSolicitudMecanico], List[TallerAsignacionFalla]]:
        """
        Desactiva en sesión todos los mecánicos activos y todas las asignaciones
        activas de la solicitud en bloque, sin flushes intermedios antes del commit.
        """
        mecs = await self.desactivar_mecanicos_activos(db, solicitud_id, fecha_desasignacion, flush=False)
        asigs = await self.desactivar_todas_asignaciones_activas(db, solicitud_id, fecha_desasignacion, flush=False)
        return mecs, asigs
