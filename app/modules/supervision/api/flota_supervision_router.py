import logging
from fastapi import APIRouter, Body, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import SessionDep, require_supervisor_or_admin
from app.modules.auth.dtos.usuario_dto import UsuarioResponseDTO
from app.modules.buses.dtos import BusCreateDTO, BusDarDeBajaDTO, BusResponseDTO
from app.modules.buses.services import bus_fleet_service


logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/buses",
    response_model=BusResponseDTO,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar nuevo bus desde panel de supervisión",
    description="Permite a la supervisora o administradores dar de alta un nuevo bus en el sistema.",
)
async def crear_bus_supervision(
    payload: BusCreateDTO = Body(...),
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
) -> BusResponseDTO:
    logger.info(
        "[SUPERVISION] Supervisora %s registrando nuevo bus patente='%s', n_bus='%s'",
        current_user.id,
        payload.patente,
        payload.n_bus,
    )
    return await bus_fleet_service.create_bus(db, dto=payload, usuario_id=current_user.id)


@router.patch(
    "/buses/{bus_id}/dar-de-baja",
    response_model=BusResponseDTO,
    summary="Dar de baja a un bus desde panel de supervisión",
    description="Permite a la supervisora desactivar un bus de la flota registrando marcas de tiempo y motivo.",
)
async def dar_de_baja_bus_supervision(
    bus_id: int = Path(..., description="ID numérico del bus", ge=1),
    payload: BusDarDeBajaDTO = Body(default_factory=BusDarDeBajaDTO),
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
) -> BusResponseDTO:
    logger.info(
        "[SUPERVISION] Supervisora %s dando de baja bus_id=%s | motivo='%s'",
        current_user.id,
        bus_id,
        payload.motivo,
    )
    return await bus_fleet_service.dar_de_baja_bus(
        db, bus_id=bus_id, dto=payload, usuario_id=current_user.id
    )
