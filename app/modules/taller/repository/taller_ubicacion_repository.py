from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.taller.models.taller_falla_evento import TallerFallaEvento
from app.modules.taller.models.taller_solicitud import TallerSolicitud
from app.modules.taller.models.taller_ubicacion import (
    Ciudad,
    OperacionResultado,
    Taller,
    TallerResultadoUbicacion,
)


class TallerUbicacionRepository:
    async def ciudades(self, db: AsyncSession) -> list[Ciudad]:
        return list((await db.scalars(select(Ciudad).order_by(Ciudad.nombre, Ciudad.id))).all())

    async def ciudad_por_codigo(self, db: AsyncSession, codigo: str) -> Ciudad | None:
        return await db.scalar(select(Ciudad).where(func.lower(Ciudad.codigo) == codigo.lower()))

    async def ciudad(self, db: AsyncSession, ciudad_id: int) -> Ciudad | None:
        return await db.get(Ciudad, ciudad_id)

    async def talleres(self, db: AsyncSession, filtros: dict):
        stmt = select(Taller).order_by(Taller.nombre, Taller.id)
        if filtros.get("ciudad_id"):
            stmt = stmt.where(Taller.ciudad_id == filtros["ciudad_id"])
        if filtros.get("tipo"):
            stmt = stmt.where(Taller.tipo == filtros["tipo"])
        if filtros.get("is_activo") is not None:
            stmt = stmt.where(Taller.is_activo == filtros["is_activo"])
        if filtros.get("q"):
            stmt = stmt.where(Taller.nombre.ilike(f"%{filtros['q'].strip()}%"))
        total = await db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
        return list((await db.scalars(stmt.offset(filtros["skip"]).limit(filtros["limit"]))).all()), total or 0

    async def taller(self, db: AsyncSession, taller_id: int) -> Taller | None:
        return await db.get(Taller, taller_id)

    def add_ciudad(self, db: AsyncSession, ciudad: Ciudad) -> None:
        db.add(ciudad)

    def add_taller(self, db: AsyncSession, taller: Taller) -> None:
        db.add(taller)

    async def refresh(self, db: AsyncSession, instancia) -> None:
        await db.refresh(instancia)

    async def get_evento_falla(self, db: AsyncSession, evento_id: int) -> TallerFallaEvento | None:
        return await db.get(TallerFallaEvento, evento_id)

    async def get_operacion_resultado(self, db: AsyncSession, operacion_id: str) -> OperacionResultado | None:
        return await db.get(OperacionResultado, operacion_id)

    def add_operacion_resultado(self, db: AsyncSession, operacion: OperacionResultado) -> None:
        db.add(operacion)

    async def solicitud_existe(self, db: AsyncSession, solicitud_id: int) -> bool:
        return await db.scalar(select(TallerSolicitud.id).where(TallerSolicitud.id == solicitud_id)) is not None

    async def get_cabecera_solicitud(self, db: AsyncSession, solicitud_id: int):
        return (await db.execute(select(TallerSolicitud.estado, TallerSolicitud.es_ot).where(TallerSolicitud.id == solicitud_id))).first()

    async def get_ultima_ubicacion_evento(self, db: AsyncSession, evento_id: int) -> TallerResultadoUbicacion | None:
        return await db.scalar(
            select(TallerResultadoUbicacion)
            .where(TallerResultadoUbicacion.evento_id == evento_id)
            .order_by(TallerResultadoUbicacion.version.desc())
            .limit(1)
        )

    async def get_talleres_por_ids(self, db: AsyncSession, ids: list[int], with_ciudad: bool = False) -> list[Taller]:
        stmt = select(Taller)
        if with_ciudad:
            stmt = stmt.join(Ciudad)
        stmt = stmt.where(Taller.id.in_(ids)).order_by(Taller.id)
        return list((await db.scalars(stmt)).all())

    async def get_ultimo_evento_id_detalle(self, db: AsyncSession, detalle_id: int) -> int | None:
        return await db.scalar(
            select(TallerFallaEvento.id)
            .where(TallerFallaEvento.detalle_id == detalle_id)
            .order_by(TallerFallaEvento.id.desc())
            .limit(1)
        )

    def add_ubicacion(self, db: AsyncSession, ubicacion: TallerResultadoUbicacion) -> None:
        db.add(ubicacion)


taller_ubicacion_repository = TallerUbicacionRepository()
