from sqlalchemy.orm import Session

from app.repositories.reserva import (
    ReservaDatosInvalidosError,
    ReservaNoDisponibleError,
    crear_solicitud_reserva,
)
from app.schemas.reserva import ReservaResultado, ReservaSolicitud


def crear_reserva(
    db: Session,
    solicitud: ReservaSolicitud,
    arrendante_id: int,
) -> ReservaResultado:
    reserva = crear_solicitud_reserva(
        db=db,
        alojamiento_id=solicitud.alojamiento_id,
        arrendante_id=arrendante_id,
        fecha_inicio=solicitud.fecha_inicio,
        fecha_fin=solicitud.fecha_fin,
        num_huespedes=solicitud.num_huespedes,
    )
    return ReservaResultado.model_validate(reserva)
