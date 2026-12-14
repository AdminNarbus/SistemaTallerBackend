from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.supervision.dtos.telegram_dto import TelegramNotificacionDTO, TelegramResultadoDTO
from app.modules.supervision.models import TelegramEnvio

MAX_INTENTOS = 3
RESERVA_TIMEOUT = timedelta(minutes=10)


class TelegramRepository:
    async def reservar(self, db: AsyncSession, envio: TelegramNotificacionDTO) -> tuple[int, int] | None:
        """El índice único arbitra entre procesos sin un SELECT previo."""
        insertar = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
        values = envio.model_dump(exclude={"parametros"}) | {"estado": "ENVIANDO"}
        stmt = insertar(TelegramEnvio).values(**values).on_conflict_do_nothing(index_elements=["clave"])
        reservado = (await db.execute(stmt.returning(TelegramEnvio.id, TelegramEnvio.intentos))).first()
        if reservado:
            return reservado.id, reservado.intentos
        return await self._reservar_reintento(db, envio)

    async def _reservar_reintento(self, db: AsyncSession, envio: TelegramNotificacionDTO) -> tuple[int, int] | None:
        ahora = datetime.now(timezone.utc)
        stmt = update(TelegramEnvio).where(
            TelegramEnvio.clave == envio.clave, TelegramEnvio.estado == "REINTENTABLE",
            TelegramEnvio.intentos < MAX_INTENTOS, TelegramEnvio.proximo_intento <= ahora,
        ).values(
            estado="ENVIANDO", intentos=TelegramEnvio.intentos + 1,
            proximo_intento=None, codigo_error=None, updated_at=ahora, mensaje=envio.mensaje,
        ).returning(TelegramEnvio.id, TelegramEnvio.intentos)
        reservado = (await db.execute(stmt)).first()
        return (reservado.id, reservado.intentos) if reservado else None

    async def registrar_resultado(self, db: AsyncSession, resultado: tuple[int, TelegramResultadoDTO]) -> None:
        envio_id, datos = resultado
        await db.execute(update(TelegramEnvio).where(TelegramEnvio.id == envio_id).values(**datos.model_dump()))

    async def expirar_reservas(self, db: AsyncSession) -> None:
        limite = datetime.now(timezone.utc) - RESERVA_TIMEOUT
        await db.execute(update(TelegramEnvio).where(
            TelegramEnvio.estado == "ENVIANDO", TelegramEnvio.updated_at < limite,
        ).values(estado="INCIERTO", codigo_error="RESERVA_EXPIRADA"))

    async def listar(self, db: AsyncSession, pagina: tuple[int, int]) -> list[TelegramEnvio]:
        skip, limit = pagina
        stmt = select(TelegramEnvio).order_by(TelegramEnvio.id.desc()).offset(skip).limit(limit)
        return list((await db.scalars(stmt)).all())

    async def listar_solicitudes_activas_vencimiento(self, db: AsyncSession) -> list[tuple]:
        from app.modules.taller.models.taller_solicitud import TallerSolicitud

        stmt = select(
            TallerSolicitud.estado,
            TallerSolicitud.fecha_creacion,
            TallerSolicitud.fecha_liberacion,
            TallerSolicitud.fecha_primer_ingreso_taller,
        ).where(TallerSolicitud.estado != "FINALIZADO")
        return list((await db.execute(stmt)).all())

    async def proximo_reintento_pendiente(self, db: AsyncSession, since: datetime) -> datetime | None:
        return await db.scalar(
            select(TelegramEnvio.proximo_intento)
            .where(
                TelegramEnvio.estado == "REINTENTABLE",
                TelegramEnvio.intentos < MAX_INTENTOS,
                TelegramEnvio.proximo_intento > since,
            )
            .order_by(TelegramEnvio.proximo_intento)
            .limit(1)
        )

    def agregar_envio(self, db: AsyncSession, envio: TelegramEnvio) -> None:
        db.add(envio)

    async def reservar_solicitud_pendiente(
        self, db: AsyncSession, tipo: str, ahora: datetime
    ) -> TelegramEnvio | None:
        from sqlalchemy import or_

        candidato = (
            select(TelegramEnvio.id)
            .where(
                TelegramEnvio.tipo == tipo,
                or_(
                    TelegramEnvio.estado == "PENDIENTE",
                    (TelegramEnvio.estado == "REINTENTABLE")
                    & (TelegramEnvio.proximo_intento <= ahora)
                    & (TelegramEnvio.intentos < MAX_INTENTOS),
                ),
            )
            .order_by(TelegramEnvio.id)
            .limit(1)
            .scalar_subquery()
        )
        stmt = (
            update(TelegramEnvio)
            .where(
                TelegramEnvio.id == candidato,
                TelegramEnvio.estado.in_(["PENDIENTE", "REINTENTABLE"]),
            )
            .values(
                estado="ENVIANDO",
                updated_at=ahora,
                intentos=TelegramEnvio.intentos
                + (TelegramEnvio.estado == "REINTENTABLE").cast(TelegramEnvio.intentos.type),
                proximo_intento=None,
            )
            .returning(TelegramEnvio)
        )
        return (await db.scalars(stmt)).first()

    async def get_by_clave(self, db: AsyncSession, clave: str) -> TelegramEnvio | None:
        return await db.scalar(select(TelegramEnvio).where(TelegramEnvio.clave == clave))


telegram_repository = TelegramRepository()
