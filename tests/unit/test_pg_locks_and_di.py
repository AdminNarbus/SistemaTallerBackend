"""Pruebas unitarias AAA para advisory locks de PostgreSQL y proveedores DI."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.pg_locks import LOCK_WHATSAPP_ALERTAS, try_advisory_xact_lock
from app.modules.auth.api.dependencies import get_auth_service, get_conductor_sync_service, get_user_service
from app.modules.buses.api.dependencies import get_bus_catalog_service, get_bus_fleet_service
from app.modules.formularios.api.dependencies import (
    get_formulario_neumatico_service,
    get_formulario_pauta_service,
)
from app.modules.supervision.api.dependencies import (
    get_formulario_pauta_service as get_sup_pauta_service,
    get_supervision_service,
)
from app.modules.supervision.services.whatsapp_timer import ejecutar_ciclo_whatsapp
from app.modules.taller.api.dependencies import (
    get_averias_service,
    get_cierre_service,
    get_cuadrilla_service,
    get_repuesto_service,
    get_solicitud_service,
    get_taller_service,
)


@pytest.mark.asyncio
async def test_try_advisory_xact_lock_omite_en_sqlite():
    """En SQLite (tests locales) retorna True sin ejecutar SQL de PostgreSQL (AAA)."""
    # Arrange
    db = MagicMock()
    db.get_bind.return_value = SimpleNamespace(dialect=SimpleNamespace(name="sqlite"))
    db.execute = AsyncMock()

    # Act
    acquired = await try_advisory_xact_lock(db, LOCK_WHATSAPP_ALERTAS)

    # Assert
    assert acquired is True
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("pg_result", [True, False])
async def test_try_advisory_xact_lock_en_postgresql(pg_result):
    """En PostgreSQL consulta pg_try_advisory_xact_lock y propaga su booleano (AAA)."""
    # Arrange
    db = MagicMock()
    db.get_bind.return_value = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))
    scalar_res = MagicMock()
    scalar_res.scalar_one.return_value = pg_result
    db.execute = AsyncMock(return_value=scalar_res)

    # Act
    acquired = await try_advisory_xact_lock(db, LOCK_WHATSAPP_ALERTAS)

    # Assert
    assert acquired is pg_result
    db.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_whatsapp_timer_omite_ciclo_si_lock_ocupado():
    """Si otro worker posee el advisory lock, el ciclo de WhatsApp no envía alertas (AAA)."""
    # Arrange
    session = MagicMock()
    notificar_mock = AsyncMock()

    # Act
    with (
        patch("app.modules.supervision.services.whatsapp_timer.try_advisory_xact_lock", AsyncMock(return_value=False)),
        patch("app.modules.supervision.services.whatsapp_timer.whatsapp_service.notificar", notificar_mock),
    ):
        executed = await ejecutar_ciclo_whatsapp(session)

    # Assert
    assert executed is False
    notificar_mock.assert_not_awaited()


def test_module_dependencies_providers_return_services():
    """Todos los módulos exponen proveedores Depends consistentes (AAA)."""
    # Arrange & Act
    providers = [
        get_auth_service(),
        get_user_service(),
        get_conductor_sync_service(),
        get_bus_catalog_service(),
        get_bus_fleet_service(),
        get_formulario_neumatico_service(),
        get_formulario_pauta_service(),
        get_supervision_service(),
        get_sup_pauta_service(),
        get_taller_service(),
        get_cuadrilla_service(),
        get_averias_service(),
        get_solicitud_service(),
        get_cierre_service(),
        get_repuesto_service(),
    ]

    # Assert
    assert all(srv is not None for srv in providers)
