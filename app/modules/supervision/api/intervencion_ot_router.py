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


@router.post("/solicitudes/{id}/asignar", response_model=SolicitudDTO)
async def asignar_fallas_supervisora(
    id: int,
    dto: AsignarFallasSupervisoraDTO,
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
):
    """
    Asignación directa de fallas a uno o varios mecánicos con un solo comentario.
    Permite co-responsabilidad si la falla ya tenía asignación previa.
    """
    logger.info(
        "[SUPERVISION] Supervisora %s asignando fallas a mecanicos_ids=%s en solicitud_id=%s",
        current_user.id,
        dto.effective_mecanicos_ids,
        id,
    )
    return await supervision_service.asignar_fallas_supervisora(
        db, solicitud_id=id, dto=dto, supervisor_id=current_user.id
    )


@router.put(
    "/solicitudes/{id}/detalles/{detalle_id}/mecanicos",
    response_model=SolicitudDTO,
    summary="Sincronizar mecánicos asignados a una avería",
)
async def actualizar_mecanicos_falla(
    id: int = Path(..., ge=1),
    detalle_id: int = Path(..., ge=1),
    dto: ActualizarMecanicosFallaDTO = Body(...),
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
) -> SolicitudDTO:
    """Reemplaza la lista activa de mecánicos asignados a una falla (permite desasignar todos)."""
    logger.info(
        "[SUPERVISION] Supervisora %s sincronizando mecánicos de detalle_id=%s en solicitud_id=%s | mecanicos_ids=%s",
        current_user.id,
        detalle_id,
        id,
        dto.effective_mecanicos_ids,
    )
    return await supervision_service.actualizar_mecanicos_falla(
        db,
        solicitud_id=id,
        detalle_id=detalle_id,
        dto=dto,
        supervisor_id=current_user.id,
    )


@router.patch("/solicitudes/{id}/estado", response_model=SolicitudDTO)
async def cambiar_estado_solicitud(
    id: int,
    dto: CambiarEstadoSolicitudDTO,
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
):
    """
    Cambio de estado administrativo de una Orden de Trabajo (OT) por parte de la supervisora o administradores.
    Permite transicionar la OT registrando un comentario justificativo en la bitácora inmutable.
    """
    logger.info(
        "[SUPERVISION] Supervisora %s cambiando estado de solicitud_id=%s a %s",
        current_user.id,
        id,
        dto.estado,
    )
    return await supervision_service.cambiar_estado_solicitud(
        db,
        solicitud_id=id,
        dto=dto,
        supervisor_id=current_user.id,
        supervisor_nombre=current_user.nombre_completo,
    )


@router.get(
    "/solicitudes/{id}",
    response_model=SolicitudDetalleSupervisionDTO,
    summary="Detalle completo de una OT para Supervisión",
    description="Consulta averías, mecánicos asignados, evidencias y bitácora de una OT. "
                "La pauta se entrega como pauta_resumen (revisadas/total). "
                "Consultar /solicitudes/{id}/pauta para el desglose de puntos.",
)
async def get_solicitud_supervision(
    id: int = Path(..., description="ID numérico de la solicitud/OT", ge=1),
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
) -> SolicitudDetalleSupervisionDTO:
    """Obtiene el detalle completo de una solicitud por su ID desde el panel de supervisión."""
    logger.info("[SUPERVISION] Consulta detalle solicitud_id=%s | supervisor_id=%s", id, current_user.id)
    return await supervision_service.get_solicitud(db, solicitud_id=id)


@router.post(
    "/solicitudes/{id}/detalles",
    response_model=SolicitudDTO,
    status_code=status.HTTP_201_CREATED,
    summary="Añadir falla a una OT desde el panel de supervisión",
    description=(
        "Permite a la supervisora agregar una avería a una OT existente, con opción de dejarla "
        "pendiente, asignarla de inmediato a un mecánico o registrarla como ya resuelta. "
        "Admite fecha_reporte opcional con zona horaria, actual o anterior; "
        "fecha_creacion conserva el momento de ingreso al sistema."
    ),
)
async def agregar_falla_supervision(
    id: int = Path(..., description="ID numérico de la solicitud/OT", ge=1),
    dto: AgregarFallaDTO = Body(...),
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
) -> SolicitudDTO:
    """Añade una avería a la orden de trabajo directamente desde la vista de detalle de la OT."""
    logger.info(
        "[SUPERVISION] Supervisora %s agregando falla a solicitud_id=%s | falla_id=%s | resuelto=%s | mecanico_resolvio_id=%s",
        current_user.id,
        id,
        dto.falla_id,
        dto.resuelto,
        dto.mecanico_resolvio_id,
    )
    return await supervision_service.agregar_falla(
        db,
        solicitud_id=id,
        dto=dto,
        supervisor_id=current_user.id,
    )


@router.patch(
    "/solicitudes/{id}/detalles/{detalle_id}/resolver",
    response_model=DetalleUpdateDTO,
    summary="Registrar resolución de avería indicando qué mecánico la reparó",
    description="Permite a la supervisora marcar una falla como resuelta especificando explícitamente el mecánico que la arregló, o reabrirla, registrando el evento en la bitácora inmutable.",
)
@router.patch(
    "/solicitudes/{id}/detalles/{detalle_id}/check",
    response_model=DetalleUpdateDTO,
    summary="Alias de resolución de avería para supervisión",
    description="Alias compatible con /check para marcar o desmarcar resolución indicando el mecánico que arregló la avería.",
)
async def resolver_falla_supervision(
    request: Request,
    id: int = Path(..., description="ID numérico de la solicitud/OT", ge=1),
    detalle_id: int = Path(..., description="ID numérico del detalle de falla", ge=1),
    resuelto: Optional[bool] = Query(None, description="Parámetro query opcional para resuelto"),
    mecanico_id: Optional[int] = Query(None, description="Parámetro query opcional para mecánico resolutor"),
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
) -> DetalleUpdateDTO:
    """Registra un cambio de falla por JSON o multipart con fotos opcionales."""
    dto, fotos = await parse_json_or_multipart(request, ResolverFallaSupervisoraDTO)
    final_dto = dto
    if resuelto is not None and dto.resuelto is None:
        final_dto.resuelto = resuelto
    if final_dto.estado is None and final_dto.resuelto is not None:
        final_dto.estado = EstadoFalla.RESUELTA if final_dto.resuelto else EstadoFalla.PENDIENTE
    if mecanico_id is not None and not final_dto.effective_mecanico_id:
        final_dto.mecanico_id = mecanico_id

    logger.info(
        "[SUPERVISION] Supervisora %s registrando resolución de falla detalle_id=%s en solicitud_id=%s | resuelto=%s | mecanico_id=%s",
        current_user.id,
        detalle_id,
        id,
        final_dto.resuelto,
        final_dto.effective_mecanico_id,
    )
    return await averias_service.check_detalle(
        db, solicitud_id=id, detalle_id=detalle_id, mecanico_id=current_user.id,
        mecanico_nombre=current_user.nombre_completo, dto=final_dto,
        actor_rol=current_user.rol, fotos=fotos,
    )


@router.delete(
    "/solicitudes/{id}/detalles/{detalle_id}",
    response_model=SolicitudDTO,
    summary="Eliminar falla de una OT por duplicidad o error",
    description="Permite a la supervisora o administradores eliminar completamente una avería duplicada o errónea de la OT con un solo clic, registrando automáticamente el evento en la bitácora inmutable.",
)
async def eliminar_falla_supervision(
    id: int = Path(..., description="ID numérico de la solicitud/OT", ge=1),
    detalle_id: int = Path(..., description="ID numérico del detalle de falla", ge=1),
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
) -> SolicitudDTO:
    """Elimina completamente la avería duplicada y registra el aviso automático en la bitácora."""
    logger.info(
        "[SUPERVISION] Supervisora %s eliminando falla detalle_id=%s en solicitud_id=%s",
        current_user.id,
        detalle_id,
        id,
    )
    return await supervision_service.eliminar_falla(
        db,
        solicitud_id=id,
        detalle_id=detalle_id,
        supervisor_id=current_user.id,
        supervisor_nombre=current_user.nombre_completo,
    )


@router.patch(
    "/solicitudes/{id}/detalles/{detalle_id}",
    response_model=SolicitudDTO,
    summary="Modificar texto de una falla con justificación opcional",
    description="Registra la corrección en la bitácora inmutable e incluye el motivo cuando se proporciona.",
)
async def editar_falla_supervision(
    id: int = Path(..., description="ID numérico de la solicitud/OT", ge=1),
    detalle_id: int = Path(..., description="ID numérico del detalle de falla", ge=1),
    dto: EditarFallaDTO = Body(...),
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
) -> SolicitudDTO:
    """Modifica la descripción de una avería desde Supervisión."""
    logger.info(
        "[SUPERVISION] Supervisora %s modificando texto de falla detalle_id=%s en solicitud_id=%s | justificacion='%s'",
        current_user.id,
        detalle_id,
        id,
        dto.justificacion,
    )
    return await supervision_service.editar_falla(
        db,
        solicitud_id=id,
        detalle_id=detalle_id,
        dto=dto,
        supervisor_id=current_user.id,
        supervisor_nombre=current_user.nombre_completo,
    )


@router.delete(
    "/solicitudes/{id}/evidencias/{evidencia_id}",
    response_model=SolicitudDTO,
    summary="Eliminar imagen inicial de la OT",
    description="Permite a la supervisora o administradores eliminar una imagen errónea subida desde el formulario inicial del chofer con un solo clic. No permite eliminar fotos de la bitácora ni de resolución.",
)
async def eliminar_evidencia_supervision(
    id: int = Path(..., description="ID numérico de la solicitud/OT", ge=1),
    evidencia_id: int = Path(..., description="ID numérico de la evidencia fotográfica", ge=1),
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
) -> SolicitudDTO:
    """Elimina la imagen inicial del formulario del chofer y registra el aviso automático en la bitácora."""
    logger.info(
        "[SUPERVISION] Supervisora %s eliminando evidencia_id=%s en solicitud_id=%s",
        current_user.id,
        evidencia_id,
        id,
    )
    return await supervision_service.eliminar_evidencia_inicial(
        db,
        solicitud_id=id,
        evidencia_id=evidencia_id,
        supervisor_id=current_user.id,
        supervisor_nombre=current_user.nombre_completo,
    )


@router.patch(
    "/solicitudes/{id}/detalles/{detalle_id}/aprobar",
    response_model=SolicitudDTO,
    summary="Dar el visto bueno a una falla pendiente de revisión",
)
async def aprobar_falla_supervision(
    id: int = Path(..., ge=1),
    detalle_id: int = Path(..., ge=1),
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
) -> SolicitudDTO:
    from app.modules.taller.services.revision_falla_service import aprobar_falla
    return await aprobar_falla(db, (id, detalle_id, current_user.id, current_user.nombre_completo))
