"""Agregar 2 nuevos ítems a la pauta preventiva (Asientos y cinturones, USB)

Revision ID: 047_add_pauta_items_asientos_usb
Revises: 046_merge_notificaciones
Create Date: 2026-12-28 14:15:00.000000

Cambios:
- Inserta de forma idempotente los ítems 11 y 12 en pauta_taller_items
- El catálogo oficial activo pasa de 10 a 12 ítems
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "047_add_pauta_items_asientos_usb"
down_revision: Union[str, None] = "046_merge_notificaciones"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


NUEVOS_ITEMS_PAUTA = [
    {"orden": 11, "categoria": "CARROCERÍA Y SEGURIDAD", "item": "Asientos y cinturones"},
    {"orden": 12, "categoria": "LUCES Y SISTEMA ELÉCTRICO", "item": "USB"},
]


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Insertar los 2 nuevos ítems si aún no existen con ese orden y nombre exacto
    for it in NUEVOS_ITEMS_PAUTA:
        conn.execute(
            sa.text("""
                INSERT INTO pauta_taller_items (orden, categoria, item, is_active)
                SELECT CAST(:orden AS INTEGER), CAST(:categoria AS VARCHAR), CAST(:item AS VARCHAR), true
                WHERE NOT EXISTS (
                    SELECT 1 FROM pauta_taller_items
                    WHERE orden = CAST(:orden AS INTEGER) AND item = CAST(:item AS VARCHAR)
                )
            """),
            {"orden": it["orden"], "categoria": it["categoria"], "item": it["item"]},
        )

    # 2. Asegurar que ambos ítems queden activos y con la categoría oficial
    for it in NUEVOS_ITEMS_PAUTA:
        conn.execute(
            sa.text("""
                UPDATE pauta_taller_items
                SET is_active = true, categoria = CAST(:categoria AS VARCHAR)
                WHERE orden = CAST(:orden AS INTEGER) AND item = CAST(:item AS VARCHAR)
            """),
            {"orden": it["orden"], "categoria": it["categoria"], "item": it["item"]},
        )

    # 3. Sincronizar secuencia PostgreSQL
    conn.execute(
        sa.text(
            "SELECT setval('pauta_taller_items_id_seq', "
            "coalesce((SELECT max(id) FROM pauta_taller_items), 1));"
        )
    )


def downgrade() -> None:
    conn = op.get_bind()

    # Desactivar los 2 nuevos ítems sin borrar filas (FK RESTRICT en taller_solicitud_pauta)
    for it in NUEVOS_ITEMS_PAUTA:
        conn.execute(
            sa.text("""
                UPDATE pauta_taller_items SET is_active = false
                WHERE orden = CAST(:orden AS INTEGER) AND item = CAST(:item AS VARCHAR)
            """),
            {"orden": it["orden"], "item": it["item"]},
        )
