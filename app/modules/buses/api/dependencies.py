"""Proveedores de Inyección de Dependencias (Depends) para el módulo Buses."""
from app.modules.buses.services import (
    BusCatalogService,
    BusFleetService,
    bus_catalog_service,
    bus_fleet_service,
)


def get_bus_catalog_service() -> BusCatalogService:
    return bus_catalog_service


def get_bus_fleet_service() -> BusFleetService:
    return bus_fleet_service
