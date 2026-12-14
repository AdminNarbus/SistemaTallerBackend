"""Facade de compatibilidad para los sub-servicios de Averías."""
import logging
from typing import Optional

from app.modules.taller.repository.taller_repository import TallerRepository, taller_repository
from app.modules.taller.services.averias_registro_service import (
    AveriasRegistroMixin,
    resolver_fecha_reporte,
    resolver_fecha_reporte_valor,
)
from app.modules.taller.services.averias_resolucion_service import AveriasResolucionMixin

logger = logging.getLogger(__name__)


class AveriasService(
    AveriasRegistroMixin,
    AveriasResolucionMixin,
):
    """
    Servicio de capa de negocio responsable de la gestión granular
    de averías/fallas en una OT.
    """

    def __init__(self, repository: Optional[TallerRepository] = None) -> None:
        self.repo = repository or taller_repository


averias_service = AveriasService()

__all__ = [
    "AveriasService",
    "averias_service",
    "resolver_fecha_reporte",
    "resolver_fecha_reporte_valor",
]
