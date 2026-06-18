-- ============================================================
-- PROYECTO FINAL: Sistema Distribuido de Ventas (Estilo OXXO)
-- Archivo: schema.cql
-- Responsable: Dev 2 (David)
-- Descripción: Keyspace y tablas CQL validadas en cqlsh
-- ============================================================

-- ------------------------------------------------------------
-- KEYSPACE
-- NetworkTopologyStrategy con replication factor 3
-- Un replica en cada nodo del cluster (rack1, rack2, rack3)
-- ------------------------------------------------------------
CREATE KEYSPACE IF NOT EXISTS tienda
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'datacenter1': 3
}
AND durable_writes = true;

USE tienda;

-- ------------------------------------------------------------
-- TABLA: ventas
-- Partition key: (sucursal_id, fecha_bucket)
--   - sucursal_id distribuye datos entre sucursales
--   - fecha_bucket agrupa ventas por día para reportes eficientes
-- Clustering key: venta_id (UUID único por venta)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ventas (
  sucursal_id     TEXT,
  fecha_bucket    DATE,
  venta_id        UUID,
  cajero          TEXT,
  productos       LIST<FROZEN<MAP<TEXT, TEXT>>>,
  total           DECIMAL,
  timestamp_venta TIMESTAMP,
  PRIMARY KEY ((sucursal_id, fecha_bucket), venta_id)
) WITH CLUSTERING ORDER BY (venta_id ASC);

-- ------------------------------------------------------------
-- TABLA: productos
-- Partition key: sucursal_id
--   - Cada sucursal tiene su propio catálogo de productos
-- Clustering key: producto_id (UUID único por producto)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS productos (
  sucursal_id TEXT,
  producto_id UUID,
  nombre      TEXT,
  precio      DECIMAL,
  stock       INT,
  PRIMARY KEY (sucursal_id, producto_id)
);

-- ------------------------------------------------------------
-- TABLA: usuarios
-- Definida por Dev 3 — incluida aquí como referencia
-- Partition key: sucursal_id
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS usuarios (
  sucursal_id   TEXT,
  username      TEXT,
  password_hash TEXT,
  rol           TEXT,   -- 'cajero' | 'admin' | 'superadmin'
  PRIMARY KEY (sucursal_id, username)
);
-- El SUPER ADMIN global se guarda con sucursal_id = 'GLOBAL' (ver seed_superadmin.py)

-- ------------------------------------------------------------
-- TABLA: auditoria
-- Bitácora de acciones administrativas (altas/bajas/ediciones).
-- Partition key fija 'AUDIT' (consulta global ordenada por tiempo).
-- Clustering key: evento_id (TIMEUUID) en orden descendente.
-- La crea automáticamente la app (ensure_admin_schema en run.py).
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS auditoria (
  scope        TEXT,
  evento_id    TIMEUUID,
  ts           TIMESTAMP,
  usuario      TEXT,
  rol          TEXT,
  sucursal_id  TEXT,
  accion       TEXT,
  detalle      TEXT,
  PRIMARY KEY (scope, evento_id)
) WITH CLUSTERING ORDER BY (evento_id DESC);
