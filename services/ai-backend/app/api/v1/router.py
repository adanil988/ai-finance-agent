"""Version 1 API router aggregation."""

from fastapi import APIRouter

from app.api.v1.analysis import router as analysis_router
from app.api.v1.auth import router as auth_router
from app.api.v1.finance import router as finance_router
from app.api.v1.health import router as health_router
from app.api.v1.imports import router as imports_router
from app.api.v1.privacy import router as privacy_router
from app.api.v1.reports import router as reports_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(finance_router)
api_v1_router.include_router(analysis_router)
api_v1_router.include_router(imports_router)
api_v1_router.include_router(reports_router)
api_v1_router.include_router(privacy_router)
