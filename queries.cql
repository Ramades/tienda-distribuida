-- ============================================================
-- PROYECTO FINAL: Sistema Distribuido de Ventas (Estilo OXXO)
-- Archivo: queries.cql
-- Responsable: Dev 2 (David)
-- Descripción: Queries CQL principales validados en cqlsh
-- ============================================================

USE tienda;

-- ============================================================
-- QUERIES DE VENTAS
-- ============================================================

-- ------------------------------------------------------------
-- INSERT venta
-- Registra una nueva venta en la sucursal activa.
-- venta_id se genera automáticamente con uuid().
-- productos es una lista de mapas con nombre, cantidad y precio.
-- ------------------------------------------------------------
INSERT INTO ventas (sucursal_id, fecha_bucket, venta_id, cajero, productos, total, timestamp_venta)
VALUES (
  'OXXO_01',
  '2026-06-13',
  uuid(),
  'cajero1',
  [{'nombre': 'Leche', 'cantidad': '2', 'precio': '22.50'},
   {'nombre': 'Refresco', 'cantidad': '1', 'precio': '18.00'}],
  62.50,
  toTimestamp(now())
);

-- ------------------------------------------------------------
-- SELECT ventas por sucursal y fecha
-- Retorna todas las ventas de una sucursal en un día específico.
-- Usado en el dashboard del cajero (reporte diario).
-- ------------------------------------------------------------
SELECT * FROM ventas
WHERE sucursal_id = 'OXXO_01'
AND fecha_bucket = '2026-06-13';

-- ------------------------------------------------------------
-- SELECT reporte diario con SUM(total)
-- Suma el total de ventas de una sucursal en el día.
-- Usado en el reporte de administrador por sucursal.
-- Nota: Cassandra no soporta GROUP BY con SUM directamente;
--       el cálculo del SUM se realiza en la capa de aplicación
--       (Python/Flask) iterando los resultados de la query anterior.
-- ------------------------------------------------------------
SELECT sucursal_id, fecha_bucket, total
FROM ventas
WHERE sucursal_id = 'OXXO_01'
AND fecha_bucket = '2026-06-13';
-- En Python: sum(row.total for row in rows)

-- ------------------------------------------------------------
-- SELECT top productos vendidos por sucursal
-- Retorna todas las ventas de la sucursal para que la app
-- cuente frecuencia de productos y calcule el top.
-- El ordenamiento se hace en la capa de aplicación.
-- ------------------------------------------------------------
SELECT venta_id, productos, total
FROM ventas
WHERE sucursal_id = 'OXXO_01'
AND fecha_bucket = '2026-06-13';
-- En Python: contar apariciones de cada producto en la lista

-- ============================================================
-- QUERIES DE PRODUCTOS
-- ============================================================

-- ------------------------------------------------------------
-- INSERT producto
-- Agrega un producto al catálogo de una sucursal.
-- ------------------------------------------------------------
INSERT INTO productos (sucursal_id, producto_id, nombre, precio, stock)
VALUES ('OXXO_01', uuid(), 'Leche Lala 1L', 22.50, 50);

-- ------------------------------------------------------------
-- SELECT catálogo de productos por sucursal
-- Retorna todos los productos disponibles en la sucursal activa.
-- Usado en la pantalla de ventas para mostrar el catálogo.
-- ------------------------------------------------------------
SELECT * FROM productos
WHERE sucursal_id = 'OXXO_01';

-- ============================================================
-- QUERIES DE USUARIOS (referencia — Dev 3)
-- ============================================================

-- ------------------------------------------------------------
-- SELECT usuario para login
-- Verifica credenciales comparando password_hash.
-- ------------------------------------------------------------
SELECT username, password_hash, rol
FROM usuarios
WHERE sucursal_id = 'OXXO_01'
AND username = 'cajero1';
