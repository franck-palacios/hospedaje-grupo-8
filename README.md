# API de hospedajes

API REST construida con FastAPI para la búsqueda de hospedajes y la solicitud de reservas del MVP.

Funcionalidades documentadas:

- **RF-010:** búsqueda de alojamientos aprobados y activos.
- **RF-011:** creación de solicitudes de reserva.

Versión actual: `0.1.0`

## Requisitos

- Python 3.10 o posterior.
- PostgreSQL 14 o posterior.
- Esquema `hospedaje` aplicado desde `schema_hospedajes.sql`.

## Configuración

Desde PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Complete `.env` con los datos reales de PostgreSQL:

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=your_database
DB_USER=your_user
DB_PASSWORD=your_password
```

No confirme ni comparta el archivo `.env`. La API devuelve `503 Service Unavailable` si la base de datos no está configurada.

## Ejecución

```powershell
python -m uvicorn app.main:app --reload
```

La API estará disponible en:

- Base: `http://127.0.0.1:8000`
- Prefijo de los endpoints: `/api/v1`
- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

## RF-010 — Búsqueda de alojamientos

### Endpoint

```text
GET /api/v1/alojamientos
```

Devuelve únicamente alojamientos cuya aprobación sea `aprobada` y cuya publicación sea `activa`.

### Parámetros de consulta

| Parámetro | Tipo | Reglas |
|---|---|---|
| `destino` | texto | Busca coincidencias parciales en ciudad, región o código de país. Máximo 120 caracteres. |
| `fecha_inicio` | fecha `YYYY-MM-DD` | Debe enviarse junto con `fecha_fin`. |
| `fecha_fin` | fecha `YYYY-MM-DD` | Debe ser posterior a `fecha_inicio`. |
| `huespedes` | entero | Mayor que cero y menor o igual a 32767. |
| `precio_min` | decimal | Precio mínimo por noche; debe ser mayor o igual a cero. |
| `precio_max` | decimal | Precio máximo por noche; debe ser mayor o igual a cero y no menor que `precio_min`. |
| `limite` | entero | Cantidad de resultados por página. Entre 1 y 100; valor predeterminado 20. |
| `desplazamiento` | entero | Cantidad de resultados a omitir; valor predeterminado 0. |

Las fechas se manejan como intervalos PostgreSQL semiabiertos `[entrada, salida)`: la fecha de salida no cuenta como noche ocupada.

Cuando se indican fechas, el hospedaje debe tener disponibilidad que cubra toda la estancia. Se excluyen bloqueos y reservas en estado `confirmada` o `finalizada` que se solapen.

### Ejemplo

```text
GET /api/v1/alojamientos?destino=Oaxaca&fecha_inicio=2027-01-10&fecha_fin=2027-01-14&huespedes=2&precio_min=500&precio_max=2500&limite=20&desplazamiento=0
```

Ejemplo con PowerShell:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/alojamientos?destino=Oaxaca&fecha_inicio=2027-01-10&fecha_fin=2027-01-14&huespedes=2&precio_min=500&precio_max=2500"
```

### Respuesta exitosa

Código: `200 OK`

```json
[
  {
    "id": 7,
    "titulo": "Cabaña junto al lago",
    "descripcion": "Hospedaje familiar",
    "ciudad": "Valle",
    "region": "Norte",
    "pais": "MX",
    "precio_noche": "1250.00",
    "moneda": "MXN",
    "max_huespedes": 4,
    "imagen_principal": "https://example.com/cabana.jpg"
  }
]
```

Las consultas sin coincidencias devuelven una lista vacía `[]`.

### Respuestas de error

| Código | Situación |
|---|---|
| `422 Unprocessable Entity` | Fecha única, rango invertido, precios incompatibles o otro parámetro fuera de las reglas. |
| `503 Service Unavailable` | La conexión a PostgreSQL no está configurada o no pudo utilizarse. |

## RF-011 — Solicitud de reserva

### Endpoint

```text
POST /api/v1/reservas
Content-Type: application/json
```

Crea una reserva en estado `solicitada`. El monto total se calcula como:

```text
monto_total = precio_noche vigente del hospedaje × número de noches
```

### Cuerpo de la solicitud

```json
{
  "alojamiento_id": 1,
  "fecha_inicio": "2027-01-10",
  "fecha_fin": "2027-01-12",
  "num_huespedes": 2,
  "arrendante_id": 4
}
```

| Campo | Tipo | Reglas |
|---|---|---|
| `alojamiento_id` | entero | Obligatorio y mayor que cero. |
| `fecha_inicio` | fecha `YYYY-MM-DD` | Obligatoria. |
| `fecha_fin` | fecha `YYYY-MM-DD` | Obligatoria y posterior a `fecha_inicio`. |
| `num_huespedes` | entero | Mayor que cero y menor o igual a 32767. |
| `arrendante_id` | entero, opcional | Mayor que cero. Puede omitirse si se envía `X-Usuario-ID`. |

No se permiten campos adicionales en el cuerpo.

### Identidad temporal del arrendante

Hasta integrar RF-002, puede identificarse al arrendante de dos formas:

1. Incluyendo `arrendante_id` en el cuerpo.
2. Enviando el encabezado `X-Usuario-ID`.

Si se envían ambos, `X-Usuario-ID` tiene prioridad.

```text
POST /api/v1/reservas
X-Usuario-ID: 8
Content-Type: application/json
```

Esta integración temporal no reemplaza la autenticación ni la autorización por rol. Antes de producción deben utilizarse el mecanismo de login previsto por RF-002 y RNF-002.

### Validaciones realizadas

Antes de crear la reserva, la API verifica:

- Que el arrendante exista y tenga rol `arrendante` y estado `activa`.
- Que el alojamiento exista.
- Que su aprobación sea `aprobada` y su publicación sea `activa`.
- Que la cantidad de huéspedes no exceda `max_huespedes`.
- Que exista una ventana de disponibilidad que cubra toda la estancia.
- Que no exista un bloqueo que se solape con el rango solicitado.
- Que no exista una reserva `confirmada` o `finalizada` que se solape.

Si las fechas son válidas, la reserva se registra dentro de una transacción y se crea una notificación para el publicador con:

- `tipo = reserva_solicitada`
- `entidad_tipo = reserva`
- `estado_referencia = solicitada`

### Respuesta exitosa

Código: `201 Created`

```json
{
  "id": 31,
  "alojamiento_id": 7,
  "arrendante_id": 4,
  "fecha_inicio": "2027-01-10",
  "fecha_fin": "2027-01-12",
  "num_huespedes": 2,
  "precio_noche": "1200.00",
  "monto_total": "2400.00",
  "moneda": "MXN",
  "estado": "solicitada"
}
```

### Respuestas de error

| Código | Situación |
|---|---|
| `400 Bad Request` | No se proporcionó `arrendante_id` ni `X-Usuario-ID`. |
| `422 Unprocessable Entity` | Campos inválidos, fecha final anterior o igual a la inicial, usuario sin permiso, hospedaje inexistente o capacidad excedida. |
| `409 Conflict` | El hospedaje no está disponible, está bloqueado o tiene una reserva confirmada/finalizada que se solapa. |
| `503 Service Unavailable` | Error SQL de PostgreSQL al registrar la reserva. |

Los errores se devuelven en el formato proporcionado por FastAPI o como texto en `detail`.

## Datos de demostración

### RF-010

Desde PowerShell, con PostgreSQL y el esquema ya aplicados:

```powershell
psql -h <DB_HOST> -p <DB_PORT> -U <DB_USER> -d <DB_NAME> -W -f .\scripts\seed_rf010.sql
```

El script crea 14 alojamientos de prueba de forma repetible y cubre combinaciones de aprobación, publicación, disponibilidad y reservas. Sin filtros, devuelve los alojamientos aprobados y activos.

Para comprobar disponibilidad:

```text
GET /api/v1/alojamientos?destino=Oaxaca&fecha_inicio=2027-01-10&fecha_fin=2027-01-12&huespedes=2&precio_min=500&precio_max=2000
```

### RF-011

Ejecute después de aplicar `schema_hospedajes.sql`:

```powershell
psql -h <DB_HOST> -p <DB_PORT> -U <DB_USER> -d <DB_NAME> -W -f .\scripts\seed_rf011.sql
```

El script crea un publicador, un arrendante y tres alojamientos aprobados y activos.

| Caso | Fechas | Resultado esperado |
|---|---|---|
| Disponible | `2030-06-01` a `2030-06-03` | Reserva creada con estado `solicitada`. |
| Excede capacidad | 5 huéspedes | Error `422`. |
| Bloqueado | `2030-06-10` a `2030-06-13` | Error `409`. |
| Reserva confirmada | `2030-07-10` a `2030-07-13` | Error `409`. |

Use los identificadores devueltos por el script:

```text
POST /api/v1/reservas
X-Usuario-ID: <usuario_id_del_arrendante>
Content-Type: application/json
```

```json
{
  "alojamiento_id": "<alojamiento_disponible_id>",
  "fecha_inicio": "2030-06-01",
  "fecha_fin": "2030-06-03",
  "num_huespedes": 2
}
```

## Pruebas

Ejecute toda la suite:

```powershell
python -m pytest
```

Las pruebas cubren:

- Combinación y validación de filtros de búsqueda.
- Fechas incompletas o invertidas.
- Creación de una reserva con estado `solicitada`.
- Cálculo y presentación del monto total.
- Identificador obligatorio del arrendante.
- Prioridad de `X-Usuario-ID` sobre `arrendante_id`.
