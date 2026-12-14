from fastapi import APIRouter

from app.modules.supervision.api.flota_supervision_router import router as flota_router
from app.modules.supervision.api.intervencion_ot_router import router as intervencion_ot_router
from app.modules.supervision.api.monitoreo_router import router as monitoreo_router
from app.modules.supervision.api.pauta_router import router as pauta_router

router = APIRouter(prefix="/supervision", tags=["supervision"])
router.include_router(pauta_router)
router.include_router(monitoreo_router)
router.include_router(flota_router)
router.include_router(intervencion_ot_router)
