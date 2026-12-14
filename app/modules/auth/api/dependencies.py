"""Proveedores de Inyección de Dependencias (Depends) para el módulo Auth."""
from app.modules.auth.services.auth_service import AuthService, auth_service
from app.modules.auth.services.conductor_sync_service import ConductorSyncService, conductor_sync_service
from app.modules.auth.services.user_service import UserService, user_service


def get_auth_service() -> AuthService:
    return auth_service


def get_user_service() -> UserService:
    return user_service


def get_conductor_sync_service() -> ConductorSyncService:
    return conductor_sync_service
