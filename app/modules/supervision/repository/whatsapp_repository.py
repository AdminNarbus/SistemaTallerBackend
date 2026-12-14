from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.supervision.dtos.whatsapp_dto import WhatsappNotificacionDTO, WhatsappResultadoDTO
from app.modules.supervision.models import WhatsappEnvio

MAX_INTENTOS = 3
RESERVA_TIMEOUT = timedelta(minutes=10)


class WhatsappRepository:
    async def reservar(self, db: AsyncSession, envio: WhatsappNotificacionDTO) -> tuple[int, int] | None:
        """El índice único arbitra entre procesos sin un SELECT previo."""
        insertar = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
        values = envio.model_dump(exclude={"parametros"}) | {"estado": "ENVIANDO"}
        stmt = insertar(WhatsappEnvio).values(**values).on_conflict_do_nothing(index_elements=["clave"])
        reservado = (await db.execute(stmt.returning(WhatsappEnvio.id, WhatsappEnvio.intentos))).first()
        if reservado:
            return reservado.id, reservado.intentos
        return await self._reservar_reintento(db, envio)

    async def _reservar_reintento(self, db: AsyncSession, envio: WhatsappNotificacionDTO) -> tuple[int, int] | None:
        ahora = datetime.now(timezone.utc)
        stmt = update(WhatsappEnvio).where(
            WhatsappEnvio.clave == envio.clave, WhatsappEnvio.estado == "REINTENTABLE",
            WhatsappEnvio.intentos < MAX_INTENTOS, WhatsappEnvio.proximo_intento <= ahora,
        ).values(
            estado="ENVIANDO", intentos=WhatsappEnvio.intentos + 1,
            proximo_intento=None, codigo_error=None, updated_at=ahora, mensaje=envio.mensaje,
        ).returning(WhatsappEnvio.id, WhatsappEnvio.intentos)
        reservado = (await db.execute(stmt)).first()
        return (reservado.id, reservado.intentos) if reservado else None

    async def registrar_resultado(self, db: AsyncSession, resultado: tuple[int, WhatsappResultadoDTO]) -> None:
        envio_id, datos = resultado
        await db.execute(update(WhatsappEnvio).where(WhatsappEnvio.id == envio_id).values(**datos.model_dump()))

    async def expirar_reservas(self, db: AsyncSession) -> None:
        limite = datetime.now(timezone.utc) - RESERVA_TIMEOUT
        await db.execute(update(WhatsappEnvio).where(
            WhatsappEnvio.estado == "ENVIANDO", WhatsappEnvio.updated_at < limite,
        ).values(estado="INCIERTO", codigo_error="RESERVA_EXPIRADA"))

    async def listar(self, db: AsyncSession, pagina: tuple[int, int]) -> list[WhatsappEnvio]:
        skip, limit = pagina
        stmt = select(WhatsappEnvio).order_by(WhatsappEnvio.id.desc()).offset(skip).limit(limit)
        return list((await db.scalars(stmt)).all())

    def agregar_envio(self, db: AsyncSession, envio: WhatsappEnvio) -> None:
        db.add(envio)

    async def reservar_solicitud_pendiente(
        self, db: AsyncSession, tipo: str, ahora: datetime
    ) -> WhatsappEnvio | None:
        from sqlalchemy import or_

        candidato = (
            select(WhatsappEnvio.id)
            .where(
                WhatsappEnvio.tipo == tipo,
                or_(
                    WhatsappEnvio.estado == "PENDIENTE",
                    (WhatsappEnvio.estado == "REINTENTABLE")
                    & (WhatsappEnvio.proximo_intento <= ahora)
                    & (WhatsappEnvio.intentos < MAX_INTENTOS),
                ),
            )
            .order_by(WhatsappEnvio.id)
            .limit(1)
            .scalar_subquery()
        )
        stmt = (
            update(WhatsappEnvio)
            .where(
                WhatsappEnvio.id == candidato,
                WhatsappEnvio.estado.in_(["PENDIENTE", "REINTENTABLE"]),
            )
            .values(
                estado="ENVIANDO",
                updated_at=ahora,
                intentos=WhatsappEnvio.intentos
                + (WhatsappEnvio.estado == "REINTENTABLE").cast(WhatsappEnvio.intentos.type),
                proximo_intento=None,
            )
            .returning(WhatsappEnvio)
        )
        return (await db.scalars(stmt)).first()

    async def get_by_clave(self, db: AsyncSession, clave: str) -> WhatsappEnvio | None:
        return await db.scalar(select(WhatsappEnvio).where(WhatsappEnvio.clave == clave))


whatsapp_repository = WhatsappRepository()
