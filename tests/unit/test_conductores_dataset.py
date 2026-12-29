import json

from app.core.seeds.conductores_dataset import (
    CONDUCTORES_DATASET,
    CONDUCTORES_DEMO_BASE,
    load_conductores_dataset,
)
from app.core.security import verify_password


def test_conductores_dataset_no_vacio():
    """Verifica que el dataset de conductores contenga registros cargables."""
    assert len(CONDUCTORES_DATASET) >= len(CONDUCTORES_DEMO_BASE)
    assert len(CONDUCTORES_DATASET) > 0


def test_conductores_dataset_unicidad_y_formato_rut():
    """Verifica la unicidad absoluta de RUTs y formato chileno estándar (sin puntos, con guión)."""
    ruts = set()
    for c in CONDUCTORES_DATASET:
        rut = c["rut"]
        assert rut, "El RUT no puede ser nulo ni vacío"
        assert "." not in rut, f"El RUT '{rut}' contiene puntos indebidos"
        assert "-" in rut, f"El RUT '{rut}' debe contener guión separador de dígito verificador"
        assert rut not in ruts, f"RUT duplicado en dataset: {rut}"
        ruts.add(rut)


def test_conductores_dataset_campos_obligatorios_sin_clave_plana():
    """Verifica campos requeridos, ausencia de claves en texto plano y formato bcrypt válido."""
    for c in CONDUCTORES_DATASET:
        assert c["nombre"], f"Nombre faltante para RUT {c['rut']}"
        assert c["apellido"], f"Apellido faltante para RUT {c['rut']}"
        assert isinstance(c["is_active"], bool), f"Estado inválido para {c['rut']}"
        assert "clave" not in c, f"No debe exponerse 'clave' en texto plano para {c['rut']}"
        assert c["password_hash"].startswith("$2b$") or c["password_hash"].startswith(
            "$2a$"
        ), f"Hash bcrypt inválido para {c['rut']}"


def test_load_conductores_dataset_desde_json_externo(tmp_path):
    """Verifica la carga desde un JSON externo sin persistir claves en texto plano."""
    seed_file = tmp_path / "conductores_seed.json"
    seed_file.write_text(
        json.dumps(
            [
                {
                    "rut": "44444444-4",
                    "nombre": "EXTERNO",
                    "apellido": "TEST",
                    "is_active": True,
                    "password": "temporal-test-password",
                }
            ]
        ),
        encoding="utf-8",
    )

    loaded = load_conductores_dataset(str(seed_file))
    assert len(loaded) == 1
    record = loaded[0]
    assert record["rut"] == "44444444-4"
    assert "password" not in record
    assert "clave" not in record
    assert verify_password("temporal-test-password", record["password_hash"])
