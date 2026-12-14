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


@router.get("/alertas", response_model=List[AlertaSupervisionDTO])
async def get_alertas_taller(
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
):
    """
    Centro de Alertas de Taller para Supervisores:
    Retorna alertas operacionales activas: buses estancados en taller, buses liberados en ruta
    con fallas pendientes prolongadas, defectos de pauta y buses sin mecánicos asignados.
    """
    logger.info("[SUPERVISION] Consulta centro de alertas | supervisor_id=%s", current_user.id)
    return await supervision_service.get_alertas_taller(db)


@router.get(
    "/mecanicos/carga",
    response_model=List[MecanicoCargaDTO],
    summary="Carga de trabajo y disponibilidad de mecánicos",
    description="Retorna la lista de mecánicos activos junto al conteo de fallas activas asignadas para balancear la carga de trabajo en la supervisión.",
)
async def get_mecanicos_con_carga(
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
) -> List[MecanicoCargaDTO]:
    """Consulta la carga de fallas activas de cada mecánico para apoyar la asignación en taller."""
    logger.info("[SUPERVISION] Consulta carga de mecánicos | supervisor_id=%s", current_user.id)
    return await supervision_service.get_mecanicos_con_carga(db)


@router.get(
    "/usuarios",
    response_model=List[UsuarioResponseDTO],
    summary="Listado paginado de usuarios para Supervisores",
    description="Retorna el listado de usuarios con soporte de paginación (default: 20 por página) y filtros opcionales. Expone X-Total-Count en cabecera.",
)
async def listar_usuarios_supervision(
    response: Response,
    skip: int = Query(DEFAULT_PAGE_SKIP, ge=0, description="Número de usuarios a omitir para paginación"),
    limit: int = Query(DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT, description="Número máximo de usuarios por página (default: 20)"),
    rol: Optional[str] = Query(None, description="Filtrar por nombre de rol (ADMIN, SUPERVISOR, MECANICO, CONDUCTOR, VISUAL)"),
    q: Optional[str] = Query(None, description="Búsqueda por texto en nombre, apellido o username"),
    is_active: Optional[bool] = Query(None, description="Filtrar por estado activo/inactivo"),
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
) -> List[UsuarioResponseDTO]:
    """
    Vista del Supervisor para gestión y auditoría del personal:
    Permite consultar los usuarios del sistema de forma paginada (20 por página por defecto),
    con filtros por rol, término de búsqueda y estado activo.
    """
    total = await auth_service.contar_usuarios(db, rol=rol, q=q, is_active=is_active)
    response.headers["X-Total-Count"] = str(total)
    logger.info(
        "[SUPERVISION] Consulta listado de usuarios | supervisor_id=%s | skip=%s | limit=%s | total=%s",
        current_user.id,
        skip,
        limit,
        total,
    )
    return await auth_service.listar_usuarios(
        db, skip=skip, limit=limit, rol=rol, q=q, is_active=is_active
    )


@router.get("/auditoria/buses-taller", response_model=List[SolicitudResumenDTO])
async def get_auditoria_buses_taller(
    response: Response,
    n_bus: Optional[str] = Query(None, description="Filtrar por número de bus"),
    estado: Optional[str] = Query(
        None,
        description=f"Filtrar por estado ({', '.join(ESTADOS_VALIDOS_AUDITORIA)})",
    ),
    mecanico_nombre: Optional[str] = Query(None, description="Filtrar por nombre, apellido o username de mecánico asignado o resolutor"),
    fecha_modificacion_desde: Optional[datetime] = Query(None, description="Fecha/hora mínima de última modificación (ISO 8601)"),
    fecha_modificacion_hasta: Optional[datetime] = Query(None, description="Fecha/hora máxima de última modificación (ISO 8601)"),
    fecha_desde: Optional[datetime] = Query(None, description="Alias de fecha_modificacion_desde"),
    fecha_hasta: Optional[datetime] = Query(None, description="Alias de fecha_modificacion_hasta"),
    ciudad_id: Optional[int] = Query(None, gt=0, description="Filtrar por ciudad acreditada en un evento"),
    taller_id: Optional[int] = Query(None, gt=0, description="Filtrar por taller responsable"),
    colaborador_id: Optional[int] = Query(None, gt=0, description="Filtrar por taller colaborador"),
    ambito: Optional[str] = Query(None, pattern="^(ACTUAL|HISTORICO|TODOS)$", description="Alcance de ubicación auditada"),
    skip: int = Query(DEFAULT_PAGE_SKIP, ge=0, description="Número de registros a omitir para paginación"),
    limit: int = Query(DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT, description="Límite máximo de solicitudes a retornar (default: 20)"),
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
):
    """
    Dashboard Auditor para Supervisores/Administradores:
    En el resumen, tiempo_taller, horas_en_taller y horas_taller_acumuladas representan permanencia física real.
    Retorna la trazabilidad completa en vivo de todos los buses en taller, incluyendo
    historial inmutable de equipos de mecánicos por turno, checks de fallas con marcas de tiempo
    y la bitácora de comentarios cronológica. Permite filtros por bus, estado, nombre/username del mecánico,
    rango de fecha de última modificación y paginación (default: 20 OTs).
    """
    f_desde = fecha_modificacion_desde or fecha_desde
    f_hasta = fecha_modificacion_hasta or fecha_hasta
    total = await supervision_service.count_auditoria_solicitudes(
        db,
        n_bus=n_bus,
        estado=estado,
        mecanico_nombre=mecanico_nombre,
        fecha_desde=f_desde,
        fecha_hasta=f_hasta,
        ciudad_id=ciudad_id,
        taller_id=taller_id,
        colaborador_id=colaborador_id,
        ambito=ambito,
    )
    response.headers["X-Total-Count"] = str(total)
    logger.info(
        "[SUPERVISION] Consulta auditoría buses taller | supervisor_id=%s | n_bus=%s | estado=%s | mecanico_nombre=%s | fecha_desde=%s | fecha_hasta=%s | skip=%s | limit=%s | total=%s",
        current_user.id,
        n_bus,
        estado,
        mecanico_nombre,
        f_desde,
        f_hasta,
        skip,
        limit,
        total,
    )
    result = await supervision_service.get_auditoria_solicitudes(
        db,
        n_bus=n_bus,
        estado=estado,
        mecanico_nombre=mecanico_nombre,
        fecha_desde=f_desde,
        fecha_hasta=f_hasta,
        ciudad_id=ciudad_id,
        taller_id=taller_id,
        colaborador_id=colaborador_id,
        ambito=ambito,
        skip=skip,
        limit=limit,
    )
    logger.debug("[SUPERVISION] Auditoría retornada | total_solicitudes=%s", len(result))
    return result


@router.get("/resumen-taller", response_model=ResumenTallerDTO)
async def get_resumen_taller(
    current_user: UsuarioResponseDTO = Depends(require_supervisor_or_admin),
    db: AsyncSession = SessionDep,
):
    """
    Resumen General y KPIs del Taller para Supervisores:
    Retorna indicadores clave de rendimiento (KPIs), desglose por estados,
    porcentaje global de fallas resueltas, categorización de averías más frecuentes,
    conteo físico de buses en taller y alertas operacionales activas.
    """
    logger.info("[SUPERVISION] Consulta resumen y KPIs del taller | supervisor_id=%s", current_user.id)
    resumen = await supervision_service.get_resumen_taller(db)
    return resumen
