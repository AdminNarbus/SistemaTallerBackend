from sqlalchemy.ext.asyncio import AsyncSession

from app.api.publica.dtos import BusTallerPublicoDTO, SolicitudPublicaDTO
from app.api.publica.repository import PublicaRepository, publica_repository


class PublicaService:
    """Servicio de lectura pública de solicitudes y buses en taller."""

    def __init__(self, repository: PublicaRepository | None = None):
        self.repository = repository or publica_repository

    async def listar_solicitudes(
        self, db: AsyncSession
    ) -> list[SolicitudPublicaDTO]:
        filas = await self.repository.list_solicitudes(db)
        return [SolicitudPublicaDTO.model_validate(fila) for fila in filas]

    async def listar_buses_en_taller(
        self, db: AsyncSession, skip: int, limit: int
    ) -> tuple[list[BusTallerPublicoDTO], int]:
        filas, total = await self.repository.list_buses_en_taller(db, skip=skip, limit=limit)
        return [BusTallerPublicoDTO.model_validate(fila) for fila in filas], total


publica_service = PublicaService()
