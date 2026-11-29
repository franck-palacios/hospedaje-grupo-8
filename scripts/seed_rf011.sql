-- Datos de demostración para RF-011 (Solicitud de reserva).
-- Ejecución repetible. Usa correos reservados example.invalid.
BEGIN;
SET LOCAL search_path = hospedaje, public;

INSERT INTO hospedaje.usuario (email, password_hash, nombre, rol, email_verificado_at)
VALUES
    ('rf011-publicador@example.invalid', 'seed-only-not-a-password',
     'Publicador de pruebas RF011', 'publicador'::hospedaje.rol_usuario, now()),
    ('rf011-arrendante@example.invalid', 'seed-only-not-a-password',
     'Arrendante de pruebas RF011', 'arrendante'::hospedaje.rol_usuario, now())
ON CONFLICT (email) DO NOTHING;

SELECT set_config(
    'app.usuario_id',
    (SELECT u.id::text FROM hospedaje.usuario AS u
     WHERE u.email = 'rf011-publicador@example.invalid'),
    true
);

WITH publicador AS (
    SELECT id
    FROM hospedaje.usuario
    WHERE email = 'rf011-publicador@example.invalid'
),
datos (titulo, descripcion, capacidad, precio) AS (
    VALUES
        ('[RF011 DEMO] Disponible', 'Alojamiento disponible para la reserva de prueba.', 4, 1200.00),
        ('[RF011 DEMO] Bloqueado', 'Alojamiento con bloqueo manual para fechas de prueba.', 2, 950.00),
        ('[RF011 DEMO] Confirmado', 'Alojamiento con una reserva confirmada para pruebas de solape.', 6, 1800.00)
)
INSERT INTO hospedaje.alojamiento (
    publicador_id, titulo, descripcion, direccion, ciudad, region, pais,
    precio_noche, moneda, max_huespedes,
    estado_aprobacion, estado_publicacion
)
SELECT
    publicador.id, datos.titulo, datos.descripcion,
    'Calle Demo RF011', 'Oaxaca', 'Oaxaca', 'MX',
    datos.precio, 'MXN', datos.capacidad,
    'aprobada'::hospedaje.estado_aprobacion,
    'activa'::hospedaje.estado_publicacion
FROM datos
CROSS JOIN publicador
WHERE NOT EXISTS (
    SELECT 1
    FROM hospedaje.alojamiento AS existente
    WHERE existente.publicador_id = publicador.id
      AND existente.titulo = datos.titulo
);

-- Ventana amplia disponible para todos los alojamientos de prueba.
INSERT INTO hospedaje.alojamiento_disponibilidad (alojamiento_id, periodo)
SELECT a.id, daterange(DATE '2030-01-01', DATE '2031-01-01', '[)')
FROM hospedaje.alojamiento AS a
WHERE a.titulo LIKE '[RF011 DEMO]%'
  AND NOT EXISTS (
      SELECT 1
      FROM hospedaje.alojamiento_disponibilidad AS d
      WHERE d.alojamiento_id = a.id
        AND d.periodo = daterange(DATE '2030-01-01', DATE '2031-01-01', '[)')
  );

-- Caso rechazado por bloqueo manual.
INSERT INTO hospedaje.alojamiento_bloqueo (alojamiento_id, periodo, motivo)
SELECT a.id, daterange(DATE '2030-06-10', DATE '2030-06-13', '[)'),
       'Bloqueo de prueba RF-011'
FROM hospedaje.alojamiento AS a
WHERE a.titulo = '[RF011 DEMO] Bloqueado'
  AND NOT EXISTS (
      SELECT 1
      FROM hospedaje.alojamiento_bloqueo AS b
      WHERE b.alojamiento_id = a.id
        AND b.periodo = daterange(DATE '2030-06-10', DATE '2030-06-13', '[)')
  );

-- Caso rechazado por reserva confirmada solapada.
SELECT set_config(
    'app.usuario_id',
    (SELECT u.id::text FROM hospedaje.usuario AS u
     WHERE u.email = 'rf011-arrendante@example.invalid'),
    true
);

INSERT INTO hospedaje.reserva (
    alojamiento_id, arrendante_id, fecha_inicio, fecha_fin,
    num_huespedes, precio_noche, monto_total, moneda, estado
)
SELECT
    a.id,
    arrendante.id,
    DATE '2030-07-10',
    DATE '2030-07-13',
    2,
    a.precio_noche,
    a.precio_noche * 3,
    a.moneda,
    'confirmada'::hospedaje.estado_reserva
FROM hospedaje.alojamiento AS a
CROSS JOIN hospedaje.usuario AS arrendante
WHERE a.titulo = '[RF011 DEMO] Confirmado'
  AND arrendante.email = 'rf011-arrendante@example.invalid'
  AND NOT EXISTS (
      SELECT 1
      FROM hospedaje.reserva AS r
      WHERE r.alojamiento_id = a.id
        AND r.fecha_inicio = DATE '2030-07-10'
        AND r.fecha_fin = DATE '2030-07-13'
        AND r.estado = 'confirmada'
  );

COMMIT;

SELECT
    u.id AS usuario_id,
    u.email,
    u.rol,
    u.estado
FROM hospedaje.usuario AS u
WHERE u.email LIKE 'rf011-%@example.invalid'
ORDER BY u.rol, u.email;

SELECT
    a.id AS alojamiento_id,
    a.titulo,
    trim(a.precio_noche::text) AS precio_noche,
    trim(a.moneda) AS moneda,
    a.max_huespedes,
    a.estado_aprobacion,
    a.estado_publicacion
FROM hospedaje.alojamiento AS a
WHERE a.titulo LIKE '[RF011 DEMO]%'
ORDER BY a.titulo;

SELECT
    r.id AS reserva_id,
    r.alojamiento_id,
    r.fecha_inicio,
    r.fecha_fin,
    r.estado
FROM hospedaje.reserva AS r
JOIN hospedaje.alojamiento AS a ON a.id = r.alojamiento_id
WHERE a.titulo LIKE '[RF011 DEMO]%'
ORDER BY r.id;
