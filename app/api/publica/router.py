from fastapi import APIRouter, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import SessionDep
from app.api.publica.dtos import BusTallerPublicoDTO, SolicitudPublicaDTO
from app.api.publica.service import publica_service

router = APIRouter(prefix="/publica", tags=["API pública"])


@router.get("/solicitudes", response_model=list[SolicitudPublicaDTO])
async def listar_solicitudes(
    response: Response,
    db: AsyncSession = SessionDep,
):
    """Todas las solicitudes, tanto OT como no OT, en todos los estados."""
    filas = await publica_service.listar_solicitudes(db)
    response.headers["X-Total-Count"] = str(len(filas))
    response.headers["Cache-Control"] = "no-store"
    return filas


@router.get("/buses-en-taller", response_model=list[BusTallerPublicoDTO])
async def listar_buses_en_taller(
    response: Response,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = SessionDep,
):
    """Buses registrados físicamente en taller, independientemente de su OT."""
    buses, total = await publica_service.listar_buses_en_taller(db, skip=skip, limit=limit)
    response.headers["X-Total-Count"] = str(total)
    response.headers["Cache-Control"] = "no-store"
    return buses
