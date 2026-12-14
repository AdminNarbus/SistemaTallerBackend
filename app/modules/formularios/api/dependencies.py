"""Proveedores de Inyección de Dependencias (Depends) para el módulo Formularios."""
from app.modules.formularios.services.formulario_neumatico_service import (
    FormularioNeumaticoService,
    formulario_neumatico_service,
)
from app.modules.formularios.services.formulario_pauta_service import (
    FormularioPautaService,
    formulario_pauta_service,
)


def get_formulario_neumatico_service() -> FormularioNeumaticoService:
    return formulario_neumatico_service


def get_formulario_pauta_service() -> FormularioPautaService:
    return formulario_pauta_service
