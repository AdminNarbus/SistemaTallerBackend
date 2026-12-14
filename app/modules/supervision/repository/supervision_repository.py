"""Facade de compatibilidad para los sub-repositorios de Supervisión."""
from app.modules.supervision.repository.supervision_auditoria_repository import (
    SupervisionAuditoriaRepository,
    _filtro_ubicacion_auditoria,
)
from app.modules.supervision.repository.supervision_metricas_repository import (
    SupervisionMetricasRepository,
)


class SupervisionRepository(
    SupervisionMetricasRepository,
    SupervisionAuditoriaRepository,
):
    """Repositorio compuesto de métricas, alertas y auditoría de Supervisión."""


supervision_repository = SupervisionRepository()

__all__ = [
    "SupervisionRepository",
    "supervision_repository",
    "_filtro_ubicacion_auditoria",
]
