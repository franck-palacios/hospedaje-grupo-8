from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ReservaSolicitud(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alojamiento_id: int = Field(gt=0)
    fecha_inicio: date
    fecha_fin: date
    num_huespedes: int = Field(gt=0, le=32767)
    arrendante_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validar_fechas(self) -> "ReservaSolicitud":
        if self.fecha_fin <= self.fecha_inicio:
            raise ValueError("fecha_fin debe ser posterior a fecha_inicio.")
        return self


class ReservaResultado(BaseModel):
    id: int
    alojamiento_id: int
    arrendante_id: int
    fecha_inicio: date
    fecha_fin: date
    num_huespedes: int
    precio_noche: Decimal
    monto_total: Decimal
    moneda: str
    estado: str
