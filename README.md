# API de hospedajes

Backend inicial con FastAPI para implementar RF-010 — Búsqueda de hospedajes.

## Requisitos

- Python 3.10 o posterior.
- PostgreSQL 14 o posterior, con el esquema de `schema_hospedajes.sql` aplicado.

## Instalación en Windows

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Completa en `.env` `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` y `DB_PASSWORD` con tus datos de conexión. No compartas ni confirmes el archivo `.env`.

## Ejecutar la API

```powershell
python -m uvicorn app.main:app --reload
```

Documentación interactiva: <http://127.0.0.1:8000/docs>

## Endpoint RF-010

`GET /api/v1/alojamientos`

Parámetros opcionales:

| Parámetro | Uso |
|---|---|
| `destino` | Busca coincidencias parciales en ciudad, región o código de país. |
| `fecha_inicio`, `fecha_fin` | Filtra fechas de entrada y salida. Deben enviarse juntas; la salida es exclusiva. |
| `huespedes` | Cantidad de huéspedes; filtra por capacidad máxima. |
| `precio_min`, `precio_max` | Rango de precio por noche. |
| `limite`, `desplazamiento` | Paginación; el límite máximo es 100. |

Ejemplo:

```text
GET /api/v1/alojamientos?destino=Oaxaca&fecha_inicio=2027-01-10&fecha_fin=2027-01-14&huespedes=2&precio_min=500&precio_max=2500
```

Los resultados incluyen alojamientos aprobados y activos. Cuando se proporcionan fechas, sólo incluyen rangos de disponibilidad que cubren toda la estancia y excluyen bloqueos y reservas confirmadas o finalizadas que se solapen. Las fechas usan intervalos `[entrada, salida)`, de acuerdo con el esquema PostgreSQL.

## Datos de demostración para RF-010

El script `scripts/seed_rf010.sql` inserta 14 alojamientos de prueba de forma repetible: todas las combinaciones de aprobación (`pendiente`, `aprobada`, `rechazada`) y publicación (`activa`, `pausada`, `eliminada`), además de ejemplos disponibles, bloqueados, reservados y sin calendario. Usa usuarios con correos `example.invalid` y contraseñas que no sirven para iniciar sesión.

Para ejecutarlo con `psql` en Windows:

```powershell
psql -h <DB_HOST> -p <DB_PORT> -U <DB_USER> -d <DB_NAME> -W -f .\scripts\seed_rf010.sql
```

`-W` solicita la contraseña de forma interactiva. El script requiere haber aplicado antes `schema_hospedajes.sql`.

Sin filtros, el endpoint devuelve los seis alojamientos de demostración aprobados y activos. Para comprobar disponibilidad, el rango del 10 al 12 de enero de 2027 devuelve sólo el alojamiento libre en Oaxaca:

```text
GET /api/v1/alojamientos?destino=Oaxaca&fecha_inicio=2027-01-10&fecha_fin=2027-01-12&huespedes=2&precio_min=500&precio_max=2000
```

Esta primera entrega cubre la búsqueda y no implementa autenticación. Antes de exponerla en producción, integra la autenticación y autorización por rol previstas en RF-002 y RNF-002.

## Endpoint RF-011

`POST /api/v1/reservas`

El cuerpo debe incluir el alojamiento, las fechas de entrada y salida, y la cantidad de huéspedes:

```json
{
  "alojamiento_id": 1,
  "fecha_inicio": "2027-01-10",
  "fecha_fin": "2027-01-12",
  "num_huespedes": 2,
  "arrendante_id": 4
}
```

La API verifica que el usuario sea un arrendante activo, que el hospedaje esté aprobado y publicado, que exista la ventana de disponibilidad, que no haya bloqueos ni reservas confirmadas que se solapen, y que la cantidad de huéspedes no exceda la capacidad. El monto se calcula con el precio vigente del alojamiento y el número de noches.

Para entornos integrados con autenticación, envíe `X-Usuario-ID` con el identificador del usuario autenticado. El encabezado tiene prioridad sobre `arrendante_id` enviado en el cuerpo. Hasta integrar RF-002, `arrendante_id` permite usar los datos de demostración.

## Datos de prueba para RF-011

Ejecute el siguiente script después de aplicar `schema_hospedajes.sql`:

```powershell
psql -h <DB_HOST> -p <DB_PORT> -U <DB_USER> -d <DB_NAME> -W -f .\scripts\seed_rf011.sql
```

El script crea un publicador, un arrendante y tres alojamientos aprobados y activos:

| Caso | Fechas | Resultado esperado |
|---|---|---|
| Disponible | `2030-06-01` a `2030-06-03` | Reserva `201` con estado `solicitada` |
| Excede capacidad | 5 huéspedes | Error `422` |
| Bloqueado | `2030-06-10` a `2030-06-13` | Error `409` |
| Reserva confirmada | `2030-07-10` a `2030-07-13` | Error `409` |

Use el `alojamiento_id` devuelto por el script y el `usuario_id` del arrendante:

```text
POST /api/v1/reservas
X-Usuario-ID: <usuario_id_del_arrendante>
Content-Type: application/json

{
  "alojamiento_id": <alojamiento_disponible_id>,
  "fecha_inicio": "2030-06-01",
  "fecha_fin": "2030-06-03",
  "num_huespedes": 2
}
```

La respuesta debe incluir `precio_noche`, `monto_total = precio_noche * 2` y `estado = "solicitada"`. El publicador del alojamiento debe recibir una fila en `hospedaje.notificacion` con `tipo = 'reserva_solicitada'`.

## Pruebas

```powershell
python -m pytest
```
