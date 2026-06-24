-- ╔══════════════════════════════════════════════════════════╗
-- ║   Script SQL — Neon (PostgreSQL)                         ║
-- ║   Black-White Bakery Simulator — Versión Web             ║
-- ╚══════════════════════════════════════════════════════════╝
--
-- No es obligatorio ejecutar esto manualmente: app.py ya crea
-- las tablas solas (CREATE TABLE IF NOT EXISTS) al iniciar.
-- Usa este script si quieres crearlas desde el editor SQL de Neon,
-- o para revisar/consultar los datos.
--
-- IMPORTANTE: ejecutar con el botón "Run" (▶), NO con "Explain".

-- ── Tabla 1: Ubicaciones (puntos del mapa) ─────────────────
CREATE TABLE IF NOT EXISTS ubicaciones (
    id          SERIAL PRIMARY KEY,
    nombre      VARCHAR(100)     NOT NULL,
    descripcion VARCHAR(255)     NULL,
    latitud     DOUBLE PRECISION NOT NULL,
    longitud    DOUBLE PRECISION NOT NULL,
    tipo        VARCHAR(50)      NULL        -- ej: 'sede', 'punto_evento', etc.
);

-- ── Tabla 2: Eventos por ubicación ────────────────────────
CREATE TABLE IF NOT EXISTS eventos_mapa (
    id           SERIAL PRIMARY KEY,
    ubicacion_id INTEGER REFERENCES ubicaciones(id),  -- NULL si es evento sin mapa
    sim_id       VARCHAR(64)  NOT NULL,   -- identifica la sesión/visitante
    fecha_hora   TIMESTAMP    NOT NULL,
    proceso_id   INTEGER      NULL,
    mensaje      VARCHAR(255) NOT NULL,
    resultado    VARCHAR(10)  NOT NULL,   -- 'OK' o 'ERROR'
    color_global VARCHAR(10)  NULL        -- 'Black' o 'White'
);

CREATE INDEX IF NOT EXISTS idx_eventos_mapa_ubicacion ON eventos_mapa (ubicacion_id);
CREATE INDEX IF NOT EXISTS idx_eventos_mapa_sim       ON eventos_mapa (sim_id);

-- ── Consultas útiles ───────────────────────────────────────
-- Ver todos los eventos recientes:
--   SELECT * FROM eventos_mapa ORDER BY id DESC LIMIT 50;
--
-- Ver solo errores:
--   SELECT * FROM eventos_mapa WHERE resultado = 'ERROR' ORDER BY fecha_hora DESC;
--
-- Ver eventos con su ubicación en el mapa:
--   SELECT e.*, u.nombre, u.latitud, u.longitud
--   FROM eventos_mapa e
--   LEFT JOIN ubicaciones u ON u.id = e.ubicacion_id
--   ORDER BY e.fecha_hora DESC LIMIT 50;
--
-- Insertar una ubicación de ejemplo:
--   INSERT INTO ubicaciones (nombre, descripcion, latitud, longitud, tipo)
--   VALUES ('Sede Principal', 'Oficina central', -12.0464, -77.0428, 'sede');
