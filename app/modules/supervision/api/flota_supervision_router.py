from datetime import datetime
import logging
from typing import List, Optional
from fastapi import APIRouter, Body, Depends, Path, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import SessionDep, require_supervisor_or_admin
from app.modules.auth.dtos.usuario_dto import UsuarioResponseDTO
from app.modules.auth.services.auth_service import auth_service
from app.modules.buses.dtos import BusCreateDTO, BusDarDeBajaDTO, BusResponseDTO
from app.modules.buses.services import bus_fleet_service
from app.modules.taller.dtos import (
    ActualizarMecanicosFallaDTO,
    AsignarFallasSupervisoraDTO,
    CambiarEstadoSolicitudDTO,
    SolicitudDTO,
    SolicitudResumenDTO,
    AgregarFallaDTO,
    EditarFallaDTO,
    ResolverFallaSupervisoraDTO,
    DetalleUpdateDTO,
)
from app.modules.taller.api.request_parsers import parse_json_or_multipart
from app.modules.taller.constants import EstadoFalla
from app.modules.supervision.constants import (
    DEFAULT_PAGE_SKIP,
    DEFAULT_PAGE_LIMIT,
    MAX_PAGE_LIMIT,
    ESTADOS_VALIDOS_AUDITORIA,
)
from app.modules.supervision.dtos import (
    ResumenTallerDTO,
    AlertaSupervisionDTO,
    MecanicoCargaDTO,
    SolicitudAuditoriaDTO,
)
from app.modules.supervision.services import supervision_service
from app.modules.supervision.api.pauta_router import router as pauta_router
from app.modules.supervision.dtos.pauta_dto import SolicitudDetalleSupervisionDTO
from app.modules.taller.services.averias_service import averias_service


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
