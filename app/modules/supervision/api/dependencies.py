"""Proveedores de Inyección de Dependencias (Depends) para el módulo Supervisión."""
from app.modules.formularios.services.formulario_pauta_service import (
    FormularioPautaService,
    formulario_pauta_service,
)
from app.modules.supervision.services import SupervisionService, supervision_service


def get_supervision_service() -> SupervisionService:
    return supervision_service


def get_formulario_pauta_service() -> FormularioPautaService:
    return formulario_pauta_service
