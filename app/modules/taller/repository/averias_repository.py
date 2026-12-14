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


class AveriasTallerRepository:
    """Sub-repositorio cohesivo de Taller (averias_repository.py)."""

    async def get_detalle_operacional(
        self, db: AsyncSession, solicitud_id: int, detalle_id: int
    ) -> Optional[TallerSolicitudDetalle]:
        """
        Carga quirúrgica de un detalle de falla específico para mutaciones atómicas,
        con joinedload de su falla y categoría en exactamente 1 sola consulta SQL.
        Evita cargar la solicitud completa para no disparar la cascada de selectinload.
        """
        stmt = (
            select(TallerSolicitudDetalle)
            .options(
                joinedload(TallerSolicitudDetalle.falla).joinedload(FallaTaller.categoria),
                joinedload(TallerSolicitudDetalle.mecanico_resolvio),
                noload(TallerSolicitudDetalle.solicitud),
                noload(TallerSolicitudDetalle.asignaciones),
            )
            .where(
                and_(
                    TallerSolicitudDetalle.id == detalle_id,
                    TallerSolicitudDetalle.solicitud_id == solicitud_id,
                )
            )
        )
        res = await db.execute(stmt)
        return res.scalar_one_or_none()

    async def get_detalles_pendientes_revision(self, db: AsyncSession, solicitud_id: int):
        resultado = await db.execute(select(TallerSolicitudDetalle).where(
            TallerSolicitudDetalle.solicitud_id == solicitud_id,
            TallerSolicitudDetalle.estado_revision == "PENDIENTE",
        ))
        return list(resultado.scalars().all())

    def add_detalle(self, db: AsyncSession, detalle: TallerSolicitudDetalle) -> None:
        db.add(detalle)

    def add_evidencia(self, db: AsyncSession, evidencia: TallerSolicitudEvidencia) -> None:
        db.add(evidencia)

    def add_evento_falla(self, db: AsyncSession, evento: TallerFallaEvento) -> None:
        db.add(evento)

    def add_evento_falla_mecanico(
        self, db: AsyncSession, evento_mecanico: TallerFallaEventoMecanico
    ) -> None:
        db.add(evento_mecanico)

    def add_falla(self, db: AsyncSession, falla: FallaTaller) -> None:
        db.add(falla)

    def add_comentario(self, db: AsyncSession, comentario_entry: TallerSolicitudComentario) -> None:
        db.add(comentario_entry)

    async def delete_detalle_con_dependencias(
        self, db: AsyncSession, solicitud_id: int, detalle_id: int
    ) -> None:
        """
        Elimina atómicamente un detalle de falla y todas sus dependencias en orden referencial estricto:
        colaboradores -> ubicaciones -> eventos_mecanicos -> eventos -> asignaciones -> desvincula evidencias -> detalle.
        """
        from app.modules.taller.models.taller_ubicacion import (
            OperacionResultado,
            TallerResultadoColaborador,
            TallerResultadoUbicacion,
        )

        if db.bind and db.bind.dialect.name == "postgresql":
            await db.execute(text("SET LOCAL narbus.permitir_depuracion = 'on'"))

        # 1. Obtener los IDs de eventos asociados al detalle
        stmt_ev = select(TallerFallaEvento.id).where(TallerFallaEvento.detalle_id == detalle_id)
        res_ev = await db.execute(stmt_ev)
        evento_ids = list(res_ev.scalars().all())

        if evento_ids:
            # 1.1 Ubicaciones de los eventos
            stmt_ub = select(TallerResultadoUbicacion.id).where(
                TallerResultadoUbicacion.evento_id.in_(evento_ids)
            )
            res_ub = await db.execute(stmt_ub)
            ubicacion_ids = list(res_ub.scalars().all())
            if ubicacion_ids:
                await db.execute(
                    delete(TallerResultadoColaborador).where(
                        TallerResultadoColaborador.ubicacion_id.in_(ubicacion_ids)
                    )
                )
                await db.execute(
                    delete(TallerResultadoUbicacion).where(
                        TallerResultadoUbicacion.id.in_(ubicacion_ids)
                    )
                )

            # 1.2 Mecánicos resolutores de eventos
            await db.execute(
                delete(TallerFallaEventoMecanico).where(
                    TallerFallaEventoMecanico.evento_id.in_(evento_ids)
                )
            )

            # 1.3 Eventos de falla
            await db.execute(
                delete(TallerFallaEvento).where(TallerFallaEvento.id.in_(evento_ids))
            )

        # 2. Operaciones idempotentes asociadas al detalle
        await db.execute(
            delete(OperacionResultado).where(OperacionResultado.detalle_id == detalle_id)
        )

        # 3. Asignaciones de falla
        await db.execute(
            delete(TallerAsignacionFalla).where(
                and_(
                    TallerAsignacionFalla.detalle_id == detalle_id,
                    TallerAsignacionFalla.solicitud_id == solicitud_id,
                )
            )
        )

        # 4. Desvincular evidencias fotográficas que apunten al detalle
        await db.execute(
            update(TallerSolicitudEvidencia)
            .where(
                and_(
                    TallerSolicitudEvidencia.detalle_id == detalle_id,
                    TallerSolicitudEvidencia.solicitud_id == solicitud_id,
                )
            )
            .values(detalle_id=None)
        )

        # 5. Eliminar el detalle
        await db.execute(
            delete(TallerSolicitudDetalle).where(
                and_(
                    TallerSolicitudDetalle.id == detalle_id,
                    TallerSolicitudDetalle.solicitud_id == solicitud_id,
                )
            )
        )

    async def get_evidencia_by_id(
        self, db: AsyncSession, evidencia_id: int
    ) -> Optional[TallerSolicitudEvidencia]:
        """Obtiene una evidencia fotográfica por su ID."""
        return await db.get(TallerSolicitudEvidencia, evidencia_id)

    async def delete_evidencia(
        self, db: AsyncSession, evidencia: TallerSolicitudEvidencia
    ) -> None:
        """Elimina físicamente el registro de evidencia de la base de datos."""
        await db.delete(evidencia)
