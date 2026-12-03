from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class SolicitudMecanicoDTO(BaseModel):
    """Representación de un mecánico trabajando activamente o con historial en una OT."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    solicitud_id: int
    mecanico_id: int
    mecanico_nombre: Optional[str] = None
    asignado_por_id: Optional[int] = None
    asignado_por_nombre: Optional[str] = None
    duracion_minutos: Optional[int] = None
    es_lider_responsable: bool = False
    is_activo: bool
    fecha_asignacion: Optional[datetime] = None
    fecha_desasignacion: Optional[datetime] = None


class TomarTrabajoDTO(BaseModel):
    """Payload para tomar una OT completa e invitar colaboradores."""
    colaboradores_ids: Optional[List[int]] = None
    colaboradores_nombres: Optional[List[str]] = None
    comentario_inicial: Optional[str] = None


class AutoasignarFallasDTO(BaseModel):
    """Payload para autoasignación atómica de averías específicas por un mecánico."""
    detalles_ids: List[int]
    comentario: Optional[str] = None
    colaboradores_ids: Optional[List[int]] = None
    unirse_a_activas: bool = Field(
        False,
        description="Si es True, permite sumarse a fallas que ya tienen otros mecánicos activos (co-responsabilidad en caliente).",
    )


class AsignarFallasSupervisoraDTO(BaseModel):
    """Una asignación grupal; mecanico_id conserva el contrato singular anterior."""
    mecanico_id: Optional[int] = None
    mecanicos_ids: Optional[List[int]] = None
    detalles_ids: List[int]
    comentario: Optional[str] = None

    @property
    def effective_mecanicos_ids(self) -> List[int]:
        ids = self.mecanicos_ids or ([self.mecanico_id] if self.mecanico_id else [])
        return list(dict.fromkeys(ids))


class ActualizarMecanicosFallaDTO(BaseModel):
    """Sincroniza la lista exacta de mecánicos activos asignados a una falla."""
    mecanicos_ids: List[int] = Field(
        default_factory=list,
        description="Lista final de IDs de mecánicos activos en la falla; lista vacía desasigna a todos.",
    )
    comentario: Optional[str] = Field(None, max_length=1000)

    @property
    def effective_mecanicos_ids(self) -> List[int]:
        return list(dict.fromkeys(self.mecanicos_ids))


class TerminarAvanceDTO(BaseModel):
    """Payload para registrar fin de turno o avance en averías asignadas."""
    detalles_ids: Optional[List[int]] = Field(
        None,
        description="Campo legado: los IDs deben pertenecer a la OT. El cierre siempre incluye todas las asignaciones y presencias activas de la cuadrilla, aunque se envíe una selección parcial.",
    )
    comentario: Optional[str] = Field(
        None,
        description="Nota de cierre de toda la cuadrilla; genera un único mensaje global y un registro de avance por falla atendida.",
    )


class LiberarTurnoDTO(BaseModel):
    """Payload para liberar turno de cuadrilla completa hacia el siguiente turno."""
    comentario: Optional[str] = None


class AgregarColaboradorDTO(BaseModel):
    """Payload para invitar uno o más colegas mecánicos al equipo de trabajo de la OT."""
    colaborador_id: Optional[int] = None
    colaborador_nombre: Optional[str] = None
    colaboradores_ids: Optional[List[int]] = None
    detalles_ids: Optional[List[int]] = None
    comentario: Optional[str] = None

    @property
    def effective_colaboradores_ids(self) -> List[int]:
        ids = list(self.colaboradores_ids or [])
        if self.colaborador_id is not None:
            ids.append(self.colaborador_id)
        return list(dict.fromkeys(ids))
