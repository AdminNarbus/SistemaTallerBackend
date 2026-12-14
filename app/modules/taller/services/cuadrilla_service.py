"""Facade de compatibilidad para los sub-servicios de Cuadrilla."""
import logging
from typing import Optional

from app.modules.taller.repository.taller_repository import TallerRepository, taller_repository
from app.modules.taller.services.cuadrilla_asignacion_service import CuadrillaAsignacionMixin
from app.modules.taller.services.cuadrilla_ingreso_service import CuadrillaIngresoMixin
from app.modules.taller.services.cuadrilla_salida_service import CuadrillaSalidaMixin
from app.modules.taller.services.mappers import orm_to_solicitud_dto

logger = logging.getLogger(__name__)


class CuadrillaService(
    CuadrillaIngresoMixin,
    CuadrillaSalidaMixin,
    CuadrillaAsignacionMixin,
):
    """
    Servicio de capa de negocio responsable de la gestión de cuadrillas,
    asignaciones colaborativas de fallas, presencia de mecánicos y término de turnos/avances.
    """

    def __init__(self, repository: Optional[TallerRepository] = None) -> None:
        self.repo = repository or taller_repository

    @staticmethod
    def _to_solicitud_dto(sol):
        return orm_to_solicitud_dto(sol)


cuadrilla_service = CuadrillaService()
