from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session


class ReservaNoDisponibleError(Exception):
    pass


class ReservaDatosInvalidosError(Exception):
    pass


def crear_solicitud_reserva(
    db: Session,
    alojamiento_id: int,
    arrendante_id: int,
    fecha_inicio,
    fecha_fin,
    num_huespedes: int,
) -> dict[str, object]:
    try:
        db.execute(
            text("SELECT set_config('search_path', 'hospedaje, public', true)")
        )
        db.execute(
            text("SELECT set_config('app.usuario_id', :usuario_id, true)"),
            {"usuario_id": str(arrendante_id)},
        )

        usuario = db.execute(
            text(
                """
                SELECT rol, estado
                FROM hospedaje.usuario
                WHERE id = :arrendante_id
                """
            ),
            {"arrendante_id": arrendante_id},
        ).mappings().first()
        if usuario is None:
            raise ReservaDatosInvalidosError("El arrendante indicado no existe.")
        if usuario["rol"] != "arrendante" or usuario["estado"] != "activa":
            raise ReservaDatosInvalidosError(
                "El usuario no tiene permiso para solicitar reservas."
            )

        alojamiento = db.execute(
            text(
                """
                SELECT id, publicador_id, precio_noche, moneda, max_huespedes,
                       estado_aprobacion, estado_publicacion
                FROM hospedaje.alojamiento
                WHERE id = :alojamiento_id
                FOR KEY SHARE
                """
            ),
            {"alojamiento_id": alojamiento_id},
        ).mappings().first()
        if alojamiento is None:
            raise ReservaDatosInvalidosError("El hospedaje indicado no existe.")
        if (
            alojamiento["estado_aprobacion"] != "aprobada"
            or alojamiento["estado_publicacion"] != "activa"
        ):
            raise ReservaNoDisponibleError(
                "El hospedaje no está disponible para reservas."
            )
        if num_huespedes > alojamiento["max_huespedes"]:
            raise ReservaDatosInvalidosError(
                "La cantidad de huéspedes excede la capacidad máxima del hospedaje."
            )

        rango_disponible = db.execute(
            text(
                """
                SELECT
                    EXISTS (
                        SELECT 1
                        FROM hospedaje.alojamiento_disponibilidad AS d
                        WHERE d.alojamiento_id = :alojamiento_id
                          AND d.periodo @> daterange(
                              CAST(:fecha_inicio AS date),
                              CAST(:fecha_fin AS date),
                              '[)'
                          )
                    )
                    AND NOT EXISTS (
                        SELECT 1
                        FROM hospedaje.alojamiento_bloqueo AS b
                        WHERE b.alojamiento_id = :alojamiento_id
                          AND b.periodo && daterange(
                              CAST(:fecha_inicio AS date),
                              CAST(:fecha_fin AS date),
                              '[)'
                          )
                    )
                    AND NOT EXISTS (
                        SELECT 1
                        FROM hospedaje.reserva AS r
                        WHERE r.alojamiento_id = :alojamiento_id
                          AND r.estado IN ('confirmada', 'finalizada')
                          AND r.periodo && daterange(
                              CAST(:fecha_inicio AS date),
                              CAST(:fecha_fin AS date),
                              '[)'
                          )
                    ) AS disponible
                """
            ),
            {
                "alojamiento_id": alojamiento_id,
                "fecha_inicio": fecha_inicio,
                "fecha_fin": fecha_fin,
            },
        ).scalar()
        if not rango_disponible:
            raise ReservaNoDisponibleError(
                "Las fechas solicitadas no están disponibles."
            )

        noches = (fecha_fin - fecha_inicio).days
        monto = (
            Decimal(noches) * Decimal(alojamiento["precio_noche"])
        ).quantize(Decimal("0.01"))

        reserva = db.execute(
            text(
                """
                INSERT INTO hospedaje.reserva (
                    alojamiento_id, arrendante_id, fecha_inicio, fecha_fin,
                    num_huespedes, precio_noche, monto_total, moneda, estado
                )
                VALUES (
                    :alojamiento_id, :arrendante_id, :fecha_inicio, :fecha_fin,
                    :num_huespedes, :precio_noche, :monto_total, :moneda,
                    'solicitada'
                )
                RETURNING id, alojamiento_id, arrendante_id, fecha_inicio,
                          fecha_fin, num_huespedes, precio_noche, monto_total,
                          moneda, estado::text AS estado
                """
            ),
            {
                "alojamiento_id": alojamiento_id,
                "arrendante_id": arrendante_id,
                "fecha_inicio": fecha_inicio,
                "fecha_fin": fecha_fin,
                "num_huespedes": num_huespedes,
                "precio_noche": alojamiento["precio_noche"],
                "monto_total": monto,
                "moneda": alojamiento["moneda"].strip(),
            },
        ).mappings().first()

        db.execute(
            text(
                """
                INSERT INTO hospedaje.notificacion (
                    usuario_id, tipo, titulo, mensaje,
                    entidad_tipo, entidad_id, estado_referencia,
                    datos, enviar_correo, estado_correo
                )
                VALUES (
                    :publicador_id, 'reserva_solicitada',
                    'Nueva solicitud de reserva',
                    :mensaje,
                    'reserva', :reserva_id, 'solicitada',
                    jsonb_build_object(
                        'alojamiento_id', :alojamiento_id,
                        'fecha_inicio', :fecha_inicio,
                        'fecha_fin', :fecha_fin
                    ),
                    false, 'no_aplica'
                )
                """
            ),
            {
                "publicador_id": alojamiento["publicador_id"],
                "mensaje": f"Se recibió una solicitud de reserva para el hospedaje {alojamiento_id}.",
                "reserva_id": reserva["id"],
                "alojamiento_id": alojamiento_id,
                "fecha_inicio": fecha_inicio,
                "fecha_fin": fecha_fin,
            },
        )
        db.commit()
        return dict(reserva)
    except (ReservaDatosInvalidosError, ReservaNoDisponibleError):
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise
