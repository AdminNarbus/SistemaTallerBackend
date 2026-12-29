"""
Cargador del dataset de conductores para seeding local y entornos configurados.

Por seguridad y privacidad, no se almacenan RUTs reales, claves en texto plano
ni hashes bcrypt literales en el código fuente. Para poblar un entorno con la
flota real, defina la variable de entorno CONDUCTORES_SEED_PATH apuntando a un
archivo JSON externo ignorado por Git (p. ej. credentials/conductores_seed.json).
"""
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.security import get_password_hash

# Datos ficticios mínimos para desarrollo local y pruebas automatizadas.
CONDUCTORES_DEMO_BASE: List[Dict[str, Any]] = [
    {"rut": "11111111-1", "nombre": "CONDUCTOR DEMO 1", "apellido": "PRUEBA UNO", "is_active": True},
    {"rut": "22222222-2", "nombre": "CONDUCTOR DEMO 2", "apellido": "PRUEBA DOS", "is_active": True},
    {"rut": "33333333-3", "nombre": "CONDUCTOR DEMO 3", "apellido": "PRUEBA TRES", "is_active": True},
]

_REQUIRED_FIELDS = ("rut", "nombre", "apellido", "is_active")


def _normalize_conductor_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """Valida campos obligatorios y normaliza un registro sin exponer claves en texto plano."""
    for field in _REQUIRED_FIELDS:
        if field not in record:
            raise ValueError(f"Registro de conductor inválido: falta el campo '{field}'.")

    password_hash = record.get("password_hash")
    if not password_hash:
        raw_password = record.get("password")
        if not raw_password:
            raise ValueError(
                f"Registro de conductor '{record['rut']}' debe incluir 'password_hash' o 'password'."
            )
        password_hash = get_password_hash(str(raw_password))

    return {
        "rut": str(record["rut"]).strip(),
        "nombre": str(record["nombre"]).strip(),
        "apellido": str(record["apellido"]).strip(),
        "is_active": bool(record["is_active"]),
        "password_hash": str(password_hash),
    }


def _build_demo_conductores() -> List[Dict[str, Any]]:
    """Genera registros demo con hashes bcrypt calculados en tiempo de ejecución."""
    demo_secret = os.getenv("CONDUCTORES_DEMO_PASSWORD")
    return [
        {
            "rut": c["rut"],
            "nombre": c["nombre"],
            "apellido": c["apellido"],
            "is_active": c["is_active"],
            "password_hash": get_password_hash(demo_secret or c["rut"].split("-")[0][:4]),
        }
        for c in CONDUCTORES_DEMO_BASE
    ]


def load_conductores_dataset(seed_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Carga el dataset de conductores desde un JSON externo o usa registros demo.

    Args:
        seed_path: Ruta explícita opcional. Si es None, lee CONDUCTORES_SEED_PATH.
    """
    resolved_path = seed_path if seed_path is not None else os.getenv("CONDUCTORES_SEED_PATH")
    if resolved_path:
        path = Path(resolved_path)
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, list):
                raise ValueError("El archivo de seed de conductores debe contener una lista JSON.")
            return [_normalize_conductor_record(item) for item in data]

    return _build_demo_conductores()


CONDUCTORES_DATASET: List[Dict[str, Any]] = load_conductores_dataset()
