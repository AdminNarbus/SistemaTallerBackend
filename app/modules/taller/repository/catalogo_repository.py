import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple
from sqlalchemy import select, update, delete, and_, or_, text, func
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy.orm import selectinload, joinedload, noload

from app.modules.auth.models.usuario import Usuario
from app.modules.buses.models.bus import Bus
from app.modules.taller.models.categoria_falla import CategoriaFalla
from app.modules.taller.models.falla_taller import FallaTaller
from app.modules.taller.models.taller_solicitud import TallerSolicitud
from app.modules.taller.models.taller_solicitud_detalle import TallerSolicitudDetalle
from app.modules.taller.models.taller_solicitud_mecanico import TallerSolicitudMecanico
from app.modules.taller.models.taller_solicitud_comentario import TallerSolicitudComentario
from app.modules.taller.models.taller_asignacion_falla import TallerAsignacionFalla
from app.modules.taller.models.pauta_taller import PautaTallerItem, TallerSolicitudPauta, TallerSolicitudPautaMecanico
from app.modules.taller.models.taller_solicitud_estadia import TallerSolicitudEstadia
from app.modules.taller.models.taller_solicitud_evidencia import TallerSolicitudEvidencia
from app.modules.taller.models.taller_falla_evento import TallerFallaEvento
from app.modules.taller.models.taller_falla_evento_mecanico import TallerFallaEventoMecanico
from app.modules.taller.models.taller_ubicacion import TallerResultadoUbicacion
from app.modules.taller.constants import DEFAULT_PAGE_SKIP, DEFAULT_PAGE_LIMIT

logger = logging.getLogger(__name__)


from app.modules.taller.utils import calcular_duracion_minutos


class CatalogoTallerRepository:
    """Sub-repositorio cohesivo de Taller (catalogo_repository.py)."""

    async def get_categorias(self, db: AsyncSession) -> List[CategoriaFalla]:
        stmt = select(CategoriaFalla).where(CategoriaFalla.is_active == True)
        res = await db.execute(stmt)
        return list(res.scalars().all())

    async def get_categorias_con_fallas(self, db: AsyncSession) -> List[dict]:
        """
        Retorna las categorías activas con su primera falla activa asociada (id, nombre, is_active, falla_id, falla_nombre).
        Optimizado a exactamente 1 sola consulta SQL con LEFT JOIN para minimizar latencia de red.
        """
        stmt = (
            select(
                CategoriaFalla.id,
                CategoriaFalla.nombre,
                CategoriaFalla.is_active,
                FallaTaller.id.label("falla_id"),
                FallaTaller.nombre.label("falla_nombre"),
            )
            .outerjoin(
                FallaTaller,
                and_(
                    FallaTaller.categoria_id == CategoriaFalla.id,
                    FallaTaller.is_active == True,
                ),
            )
            .where(CategoriaFalla.is_active == True)
            .order_by(CategoriaFalla.id.asc(), FallaTaller.id.asc())
        )
        res = await db.execute(stmt)
        seen_cats = set()
        resultado = []
        for cat_id, cat_nom, cat_act, f_id, f_nom in res.all():
            if cat_id not in seen_cats:
                seen_cats.add(cat_id)
                resultado.append({
                    "id": cat_id,
                    "nombre": cat_nom,
                    "is_active": cat_act,
                    "falla_id": f_id,
                    "falla_nombre": f_nom,
                })
        return resultado

    async def get_categoria_by_id(self, db: AsyncSession, categoria_id: int) -> Optional[CategoriaFalla]:
        return await db.get(CategoriaFalla, categoria_id)

    async def get_fallas(self, db: AsyncSession, categoria_id: Optional[int] = None) -> List[FallaTaller]:
        stmt = (
            select(FallaTaller)
            .where(FallaTaller.is_active == True)
            .options(joinedload(FallaTaller.categoria))
        )
        if categoria_id:
            stmt = stmt.where(FallaTaller.categoria_id == categoria_id)
        res = await db.execute(stmt)
        return list(res.scalars().all())

    async def get_falla_by_id(self, db: AsyncSession, falla_id: int) -> Optional[FallaTaller]:
        stmt = select(FallaTaller).options(joinedload(FallaTaller.categoria)).where(FallaTaller.id == falla_id)
        res = await db.execute(stmt)
        return res.scalar_one_or_none()

    async def find_falla_activa_by_categoria(self, db: AsyncSession, categoria_id: int) -> Optional[int]:
        stmt = (
            select(FallaTaller.id)
            .where(and_(FallaTaller.categoria_id == categoria_id, FallaTaller.is_active == True))
            .order_by(FallaTaller.id)
            .limit(1)
        )
        res = await db.execute(stmt)
        return res.scalar_one_or_none()

    async def find_fallas_activas_by_categorias(
        self, db: AsyncSession, categoria_ids: List[int]
    ) -> dict[int, tuple[int, str, str]]:
        """
        Retorna un mapa {categoria_id: (falla_id, falla_nombre, categoria_nombre)} consultando directamente la BD.
        """
        if not categoria_ids:
            return {}

        stmt = (
            select(FallaTaller.categoria_id, FallaTaller.id, FallaTaller.nombre, CategoriaFalla.nombre)
            .join(CategoriaFalla, CategoriaFalla.id == FallaTaller.categoria_id)
            .where(
                and_(
                    FallaTaller.categoria_id.in_(categoria_ids),
                    FallaTaller.is_active == True,
                )
            )
            .order_by(FallaTaller.id.asc())
        )
        res = await db.execute(stmt)
        result: dict[int, tuple[int, str, str]] = {}
        for cat_id, f_id, f_nom, c_nom in res.all():
            if cat_id not in result:
                result[cat_id] = (f_id, f_nom, c_nom)
        return result

    async def get_fallas_info_by_ids(
        self, db: AsyncSession, falla_ids: List[int]
    ) -> Dict[int, dict]:
        """
        Retorna diccionario con metadata y categoría de fallas por sus IDs consultando directamente la BD.
        """
        if not falla_ids:
            return {}

        stmt = (
            select(FallaTaller)
            .options(joinedload(FallaTaller.categoria))
            .where(FallaTaller.id.in_(falla_ids))
        )
        res = await db.execute(stmt)
        result: Dict[int, dict] = {}
        for f in res.scalars().all():
            result[f.id] = {
                "id": f.id,
                "nombre": f.nombre,
                "categoria_id": f.categoria_id,
                "cat_id": f.categoria.id if f.categoria else f.categoria_id,
                "cat_nombre": f.categoria.nombre if f.categoria else None,
                "cat_active": f.categoria.is_active if f.categoria else True,
            }
        return result

    async def find_falla_otro(self, db: AsyncSession) -> Optional[int]:
        stmt_cat_otro = select(CategoriaFalla.id).where(CategoriaFalla.nombre == "OTRO").limit(1)
        res_cat_otro = await db.execute(stmt_cat_otro)
        otro_id = res_cat_otro.scalar_one_or_none()
        if otro_id:
            stmt_f_otro = select(FallaTaller.id).where(
                and_(FallaTaller.categoria_id == otro_id, FallaTaller.is_active == True)
            ).limit(1)
            return (await db.execute(stmt_f_otro)).scalar_one_or_none()
        return None
