from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.buses.models.bus import Bus
from app.modules.taller.models.taller_solicitud import TallerSolicitud


class PublicaRepository:
    """Repositorio de lectura para endpoints públicos de consulta."""

    async def list_solicitudes(self, db: AsyncSession):
        stmt = select(
            TallerSolicitud.id,
            TallerSolicitud.n_bus,
            TallerSolicitud.es_ot,
            TallerSolicitud.estado,
            TallerSolicitud.descripcion_general,
            TallerSolicitud.fecha_creacion,
            TallerSolicitud.fecha_actualizacion,
        ).order_by(TallerSolicitud.id)
        return (await db.execute(stmt)).mappings().all()

    async def list_buses_en_taller(
        self, db: AsyncSession, skip: int, limit: int
    ) -> tuple[list[dict], int]:
        filtro = Bus.en_taller.is_(True)
        stmt = (
            select(
                Bus.id,
                Bus.n_bus,
                Bus.patente,
                Bus.marca,
                Bus.modelo,
                Bus.en_taller,
                func.count().over().label("total_count"),
            )
            .where(filtro)
            .order_by(Bus.id)
            .offset(skip)
            .limit(limit)
        )
        rows = (await db.execute(stmt)).mappings().all()
        if rows:
            total = int(rows[0]["total_count"])
            return [dict(row) for row in rows], total
        # Si offset > 0 y la página quedó vacía, consultamos el total real.
        total = int(await db.scalar(select(func.count()).select_from(Bus).where(filtro)) or 0)
        return [], total


publica_repository = PublicaRepository()
