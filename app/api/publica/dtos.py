from datetime import datetime
from pydantic import BaseModel, ConfigDict

from app.modules.taller.dtos.estado_visible_dto import EstadoVisibleDTO


class SolicitudPublicaDTO(EstadoVisibleDTO):
    model_config = ConfigDict(from_attributes=True)

    id: int
    n_bus: str
    descripcion_general: str | None = None
    fecha_creacion: datetime
    fecha_actualizacion: datetime | None = None


class BusTallerPublicoDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    n_bus: str | None
    patente: str
    marca: str | None
    modelo: str | None
    en_taller: bool
