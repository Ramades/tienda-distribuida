# API Reference — Sistema Distribuido de Ventas OXXO
**Base URL:** `http://127.0.0.1:5000`

---

## Autenticación

### POST /login
Inicia sesión y crea una sesión con sucursal y rol.

**Request:**
```json
{
  "sucursal_id": "OXXO_01",
  "username": "cajero01",
  "password": "cajero01123"
}
```

**Response exitoso (200):**
```json
{
  "mensaje": "Login exitoso",
  "rol": "cajero",
  "sucursal_id": "OXXO_01"
}
```

**Response error (404):**
```json
{ "error": "Usuario no encontrado" }
```

**Response error (401):**
```json
{ "error": "Contraseña incorrecta" }
```

---

### POST /logout
Destruye la sesión activa.

**Response (200):**
```json
{ "mensaje": "Sesión cerrada" }
```

---

## Productos

### GET /productos
Retorna el catálogo de productos de la sucursal en sesión. Requiere login.

**Response (200):**
```json
[
  {
    "producto_id": "15f9000b-12f1-44af-8e85-36c9b1865229",
    "nombre": "Pilas Duracell AA",
    "precio": 45.0,
    "stock": 17
  }
]
```

**Response error (401):**
```json
{ "error": "No has iniciado sesión" }
```

---

## Ventas

### POST /venta
Registra una nueva venta en la sucursal activa. Requiere login.

**Request:**
```json
{
  "productos": [
    { "nombre": "Pilas Duracell AA", "cantidad": 2, "precio": 45.0 },
    { "nombre": "Gansito", "cantidad": 1, "precio": 16.0 }
  ]
}
```

**Response (200):**
```json
{
  "mensaje": "Venta registrada",
  "folio": "1dac981b-6f85-4b80-a398-3210ece73b77",
  "total": 106.0,
  "sucursal_id": "OXXO_01"
}
```

---

## Reportes

### GET /reporte/sucursal
Retorna las ventas del día de la sucursal en sesión. Requiere login.

**Response (200):**
```json
{
  "sucursal_id": "OXXO_01",
  "fecha": "2026-06-15",
  "total_dia": 106.0,
  "ventas": [
    {
      "folio": "1dac981b-6f85-4b80-a398-3210ece73b77",
      "cajero": "cajero01",
      "productos": [
        { "nombre": "Pilas Duracell AA", "cantidad": "2", "precio": "45.0" }
      ],
      "total": 106.0,
      "hora": "2026-06-15 20:30:00"
    }
  ]
}
```

---

### GET /reporte/admin
Retorna resumen de ventas de las 10 sucursales. Solo accesible con rol admin.

**Response (200):**
```json
{
  "fecha": "2026-06-15",
  "sucursales": [
    { "sucursal_id": "OXXO_01", "num_ventas": 1, "total_dia": 106.0 },
    { "sucursal_id": "OXXO_02", "num_ventas": 0, "total_dia": 0.0 }
  ],
  "total_general": 106.0
}
```

**Response error (403):**
```json
{ "error": "No tienes permiso para esto" }
```

---

## Usuarios de prueba

| Sucursal | Usuario   | Contraseña    | Rol    |
|----------|-----------|---------------|--------|
| OXXO_01  | cajero01  | cajero01123   | cajero |
| OXXO_01  | admin01   | admin01123    | admin  |
| OXXO_02  | cajero02  | cajero02123   | cajero |
| OXXO_02  | admin02   | admin02123    | admin  |
| ...      | ...       | ...           | ...    |
| OXXO_10  | cajero10  | cajero10123   | cajero |
| OXXO_10  | admin10   | admin10123    | admin  |
| GLOBAL   | super     | super123      | superadmin |

> El **superadmin** se crea con `python seed_superadmin.py`. En el login se
> elige la opción "🌐 Central (Super Admin)" (sucursal `GLOBAL`).

---

## Administración (rol `admin` / `superadmin`)

Todos requieren login. `admin` opera **solo su sucursal**; `superadmin` puede
indicar `?sucursal_id=OXXO_0X` o consultar **todas** (global). Parámetros
comunes: `dias` (7/30/90, máx 90), `sucursal_id` (solo superadmin).

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET    | `/admin/dashboard`            | KPIs + series para gráficas (por día, sucursal, cajero, producto) |
| GET    | `/admin/reporte/cajeros`      | Ventas, unidades, ticket promedio por cajero |
| GET    | `/admin/reporte/productos`    | Inventario por producto y su distribución entre sucursales + vendidos |
| GET    | `/admin/inventario/alertas`   | Productos con stock ≤ umbral (`?umbral=15`) |
| GET    | `/admin/productos`            | Lista de productos para gestión |
| POST   | `/admin/producto`             | Alta `{nombre, precio, stock, sucursal_id|"TODAS"}` |
| PUT    | `/admin/producto`             | Edita `{sucursal_id, producto_id, nombre?, precio?, stock?}` |
| DELETE | `/admin/producto`             | Baja `{sucursal_id, producto_id}` |
| GET    | `/admin/usuarios`             | Lista de trabajadores |
| POST   | `/admin/usuario`              | Alta `{username, password, rol, sucursal_id}` |
| PUT    | `/admin/usuario`              | Cambia `{sucursal_id, username, nuevo_username?, nueva_password?}` |
| DELETE | `/admin/usuario`              | Baja `{sucursal_id, username}` |
| GET    | `/admin/auditoria`            | Bitácora de acciones (**solo superadmin**) |
| GET    | `/admin/export/ventas.csv`    | Exporta ventas del periodo a CSV |
| GET    | `/admin/export/inventario.csv`| Exporta inventario a CSV |

### Vistas web (frontend)
`/panel` (gráficas), `/gestion` (CRUD productos y trabajadores),
`/reportes` (comparativa por sucursal/cajero/producto), `/auditoria` (superadmin).