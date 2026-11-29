from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.reserva import (
    ReservaDatosInvalidosError,
    ReservaNoDisponibleError,
)
from app.schemas.reserva import ReservaResultado, ReservaSolicitud
from app.services.reserva import crear_reserva

router = APIRouter()


@router.post("", response_model=ReservaResultado, status_code=status.HTTP_201_CREATED)
def solicitar_reserva(
    solicitud: ReservaSolicitud,
    db: Session = Depends(get_db),
    x_usuario_id: int | None = Header(default=None, alias="X-Usuario-ID"),
) -> ReservaResultado:
    arrendante_id = x_usuario_id or solicitud.arrendante_id
    if arrendante_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debe proporcionar el identificador del arrendante.",
        )

    try:
        return crear_reserva(db, solicitud, arrendante_id)
    except ReservaDatosInvalidosError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except ReservaNoDisponibleError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No fue posible registrar la reserva.",
        ) from error
