from decimal import Decimal

from fastapi.testclient import TestClient

from app.api.v1.endpoints import reservas
from app.db.session import get_db
from app.main import app
from app.schemas.reserva import ReservaResultado, ReservaSolicitud


def test_solicitud_crea_reserva_pendiente(monkeypatch):
    app.dependency_overrides[get_db] = lambda: object()
    solicitud_recibida = {}

    def crear_falso(db, solicitud, arrendante_id):
        solicitud_recibida["solicitud"] = solicitud
        solicitud_recibida["arrendante_id"] = arrendante_id
        return ReservaResultado(
            id=31,
            alojamiento_id=solicitud.alojamiento_id,
            arrendante_id=arrendante_id,
            fecha_inicio=solicitud.fecha_inicio,
            fecha_fin=solicitud.fecha_fin,
            num_huespedes=solicitud.num_huespedes,
            precio_noche=Decimal("1200.00"),
            monto_total=Decimal("2400.00"),
            moneda="MXN",
            estado="solicitada",
        )

    monkeypatch.setattr(reservas, "crear_reserva", crear_falso)

    try:
        response = TestClient(app).post(
            "/api/v1/reservas",
            json={
                "alojamiento_id": 7,
                "fecha_inicio": "2027-01-10",
                "fecha_fin": "2027-01-12",
                "num_huespedes": 2,
                "arrendante_id": 4,
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    assert response.json()["estado"] == "solicitada"
    assert response.json()["monto_total"] == "2400.00"
    assert solicitud_recibida["arrendante_id"] == 4
    assert isinstance(solicitud_recibida["solicitud"], ReservaSolicitud)


def test_solicitud_requiere_identificador_de_arrendante():
    response = TestClient(app).post(
        "/api/v1/reservas",
        json={
            "alojamiento_id": 7,
            "fecha_inicio": "2027-01-10",
            "fecha_fin": "2027-01-12",
            "num_huespedes": 2,
        },
    )

    assert response.status_code == 400


def test_solicitud_rechaza_rango_invertido():
    response = TestClient(app).post(
        "/api/v1/reservas",
        json={
            "alojamiento_id": 7,
            "fecha_inicio": "2027-01-12",
            "fecha_fin": "2027-01-10",
            "num_huespedes": 2,
            "arrendante_id": 4,
        },
    )

    assert response.status_code == 422


def test_encabezado_usuario_tiene_prioridad(monkeypatch):
    app.dependency_overrides[get_db] = lambda: object()
    recibido = {}

    def crear_falso(db, solicitud, arrendante_id):
        recibido["arrendante_id"] = arrendante_id
        return ReservaResultado(
            id=32,
            alojamiento_id=7,
            arrendante_id=arrendante_id,
            fecha_inicio=solicitud.fecha_inicio,
            fecha_fin=solicitud.fecha_fin,
            num_huespedes=2,
            precio_noche=Decimal("500.00"),
            monto_total=Decimal("1000.00"),
            moneda="MXN",
            estado="solicitada",
        )

    monkeypatch.setattr(reservas, "crear_reserva", crear_falso)

    try:
        response = TestClient(app).post(
            "/api/v1/reservas",
            headers={"X-Usuario-ID": "8"},
            json={
                "alojamiento_id": 7,
                "fecha_inicio": "2027-01-10",
                "fecha_fin": "2027-01-12",
                "num_huespedes": 2,
                "arrendante_id": 4,
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    assert recibido["arrendante_id"] == 8
