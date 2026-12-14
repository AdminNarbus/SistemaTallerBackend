"""Facade de compatibilidad para los sub-repositorios de Taller."""
from app.modules.taller.repository.averias_repository import AveriasTallerRepository
from app.modules.taller.repository.catalogo_repository import CatalogoTallerRepository
from app.modules.taller.repository.cuadrilla_repository import CuadrillaTallerRepository
from app.modules.taller.repository.estadias_repository import EstadiasTallerRepository
from app.modules.taller.repository.pauta_taller_repository import PautaTallerRepository
from app.modules.taller.repository.solicitud_repository import SolicitudTallerRepository
from app.modules.taller.utils import calcular_duracion_minutos


def clear_taller_repository_caches() -> None:
    """Función de compatibilidad (no-op: los catálogos se consultan directamente desde la BD)."""
    pass


# Re-exportación para interoperabilidad hacia atrás con tests y servicios legados
_calcular_duracion_minutos = calcular_duracion_minutos


class TallerRepository(
    CatalogoTallerRepository,
    SolicitudTallerRepository,
    CuadrillaTallerRepository,
    AveriasTallerRepository,
    PautaTallerRepository,
    EstadiasTallerRepository,
):
    """
    Capa de acceso a datos pura (SQL/ORM) para el módulo de Taller de Mantención.
    Compuesta por 6 sub-repositorios cohesivos por sub-agregado.
    NO contiene lógica de negocio ni llamadas a db.commit().
    """


taller_repository = TallerRepository()
