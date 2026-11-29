from fastapi import APIRouter

from app.api.v1.endpoints.alojamientos import router as alojamientos_router
from app.api.v1.endpoints.reservas import router as reservas_router

api_router = APIRouter()
api_router.include_router(alojamientos_router, prefix="/alojamientos", tags=["Alojamientos"])
api_router.include_router(reservas_router, prefix="/reservas", tags=["Reservas"])
