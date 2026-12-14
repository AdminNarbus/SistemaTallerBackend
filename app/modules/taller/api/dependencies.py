"""Proveedores de Inyección de Dependencias (Depends) para el módulo Taller."""
from app.modules.taller.services.averias_service import AveriasService, averias_service
from app.modules.taller.services.cierre_service import CierreService, cierre_service
from app.modules.taller.services.cuadrilla_service import CuadrillaService, cuadrilla_service
from app.modules.taller.services.repuesto_service import RepuestoService, repuesto_service
from app.modules.taller.services.solicitud_service import SolicitudService, solicitud_service
from app.modules.taller.services.taller_service import TallerService, taller_service


def get_taller_service() -> TallerService:
    return taller_service


def get_cuadrilla_service() -> CuadrillaService:
    return cuadrilla_service


def get_averias_service() -> AveriasService:
    return averias_service


def get_solicitud_service() -> SolicitudService:
    return solicitud_service


def get_cierre_service() -> CierreService:
    return cierre_service


def get_repuesto_service() -> RepuestoService:
    return repuesto_service
