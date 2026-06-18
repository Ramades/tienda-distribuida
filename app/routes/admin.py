"""
Rutas de administración (admin de sucursal y superadmin global).

- admin       -> gestiona SOLO su sucursal
- superadmin  -> gestiona cualquier sucursal y ve agregados globales

No modifica auth.py / ventas.py / reportes.py. Se registra como blueprint
aparte en run.py.
"""
import csv
import io
import uuid
from datetime import date, datetime, timedelta

from flask import Blueprint, request, session, jsonify, Response
import bcrypt

import app as app_module
from app.middlewares import requiere_login, requiere_rol

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

SUCURSALES = [f'OXXO_{i:02d}' for i in range(1, 11)]
UMBRAL_STOCK_BAJO = 15  # productos con stock <= esto se consideran "por agotarse"


def get_db():
    return app_module.session


# ------------------------------------------------------------------
# Esquema adicional (bitácora de auditoría)
# ------------------------------------------------------------------
def ensure_admin_schema():
    """Crea la tabla de auditoría si no existe. Llamado desde run.py tras init_db()."""
    get_db().execute("""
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
        ) WITH CLUSTERING ORDER BY (evento_id DESC)
    """)


def registrar_auditoria(accion, detalle, sucursal_id=None):
    u = session['usuario']
    get_db().execute(
        """INSERT INTO auditoria (scope, evento_id, ts, usuario, rol, sucursal_id, accion, detalle)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        ('AUDIT', uuid.uuid1(), datetime.now(), u['username'], u['rol'],
         sucursal_id or u['sucursal_id'], accion, detalle)
    )


# ------------------------------------------------------------------
# Helpers de permisos
# ------------------------------------------------------------------
def es_superadmin():
    return session['usuario']['rol'] == 'superadmin'


def sucursales_en_alcance(sucursal_param=None):
    """Lista de sucursales que el usuario puede consultar/gestionar.
    - superadmin: todas, o la indicada en `sucursal_param` si es válida
    - admin: siempre su propia sucursal
    """
    if es_superadmin():
        if sucursal_param and sucursal_param in SUCURSALES:
            return [sucursal_param]
        return list(SUCURSALES)
    return [session['usuario']['sucursal_id']]


def puede_gestionar(sucursal_id):
    return es_superadmin() or session['usuario']['sucursal_id'] == sucursal_id


# ------------------------------------------------------------------
# Iterador de ventas sobre un rango de días (la PK incluye fecha_bucket)
# ------------------------------------------------------------------
def iter_ventas(sucursales, dias):
    hoy = date.today()
    fechas = [hoy - timedelta(days=d) for d in range(dias)]
    stmt = get_db().prepare(
        "SELECT sucursal_id, venta_id, cajero, productos, total, timestamp_venta, fecha_bucket "
        "FROM ventas WHERE sucursal_id = ? AND fecha_bucket = ?"
    )
    for s in sucursales:
        for f in fechas:
            for row in get_db().execute(stmt, (s, f)):
                yield row


# ==================================================================
# DASHBOARD / GRÁFICAS
# ==================================================================
@admin_bp.route('/dashboard', methods=['GET'])
@requiere_login
@requiere_rol('admin')
def dashboard():
    dias = min(int(request.args.get('dias', 30)), 90)
    sucursales = sucursales_en_alcance(request.args.get('sucursal_id'))
    cajero_filtro = request.args.get('cajero')  # opcional

    total_ventas = 0
    ingresos = 0.0
    por_sucursal = {s: {'num': 0, 'total': 0.0} for s in sucursales}
    por_dia = {}
    por_cajero = {}
    por_producto = {}  # nombre -> {unidades, ingresos}

    for v in iter_ventas(sucursales, dias):
        if cajero_filtro and v.cajero != cajero_filtro:
            continue
        total = float(v.total)
        total_ventas += 1
        ingresos += total

        por_sucursal[v.sucursal_id]['num'] += 1
        por_sucursal[v.sucursal_id]['total'] += total

        dia = str(v.fecha_bucket)
        d = por_dia.setdefault(dia, {'num': 0, 'total': 0.0})
        d['num'] += 1
        d['total'] += total

        clave_cajero = (v.cajero, v.sucursal_id)
        c = por_cajero.setdefault(clave_cajero, {'num': 0, 'total': 0.0})
        c['num'] += 1
        c['total'] += total

        for p in (v.productos or []):
            nombre = p.get('nombre', '?')
            cant = int(p.get('cantidad', 0))
            precio = float(p.get('precio', 0))
            pr = por_producto.setdefault(nombre, {'unidades': 0, 'ingresos': 0.0})
            pr['unidades'] += cant
            pr['ingresos'] += cant * precio

    ventas_por_sucursal = [
        {'sucursal_id': s, 'num_ventas': d['num'], 'total': round(d['total'], 2)}
        for s, d in sorted(por_sucursal.items())
    ]
    ventas_por_dia = [
        {'fecha': f, 'num_ventas': d['num'], 'total': round(d['total'], 2)}
        for f, d in sorted(por_dia.items())
    ]
    ventas_por_cajero = sorted(
        [{'cajero': c, 'sucursal_id': s, 'num_ventas': d['num'], 'total': round(d['total'], 2)}
         for (c, s), d in por_cajero.items()],
        key=lambda x: x['total'], reverse=True
    )
    top_productos = sorted(
        [{'nombre': n, 'unidades': d['unidades'], 'ingresos': round(d['ingresos'], 2)}
         for n, d in por_producto.items()],
        key=lambda x: x['unidades'], reverse=True
    )

    return jsonify({
        'periodo_dias': dias,
        'alcance': 'GLOBAL' if len(sucursales) > 1 else sucursales[0],
        'kpis': {
            'total_ventas': total_ventas,
            'ingresos': round(ingresos, 2),
            'ticket_promedio': round(ingresos / total_ventas, 2) if total_ventas else 0,
            'productos_distintos': len(por_producto),
        },
        'ventas_por_sucursal': ventas_por_sucursal,
        'ventas_por_dia': ventas_por_dia,
        'ventas_por_cajero': ventas_por_cajero,
        'top_productos': top_productos,
    })


# ==================================================================
# REPORTE POR CAJERO
# ==================================================================
@admin_bp.route('/reporte/cajeros', methods=['GET'])
@requiere_login
@requiere_rol('admin')
def reporte_cajeros():
    dias = min(int(request.args.get('dias', 30)), 90)
    sucursales = sucursales_en_alcance(request.args.get('sucursal_id'))

    por_cajero = {}
    for v in iter_ventas(sucursales, dias):
        clave = (v.cajero, v.sucursal_id)
        c = por_cajero.setdefault(clave, {'num': 0, 'total': 0.0, 'unidades': 0})
        c['num'] += 1
        c['total'] += float(v.total)
        for p in (v.productos or []):
            c['unidades'] += int(p.get('cantidad', 0))

    cajeros = sorted(
        [{'cajero': c, 'sucursal_id': s,
          'num_ventas': d['num'],
          'unidades_vendidas': d['unidades'],
          'total': round(d['total'], 2),
          'ticket_promedio': round(d['total'] / d['num'], 2) if d['num'] else 0}
         for (c, s), d in por_cajero.items()],
        key=lambda x: x['total'], reverse=True
    )
    return jsonify({'periodo_dias': dias, 'cajeros': cajeros})


# ==================================================================
# REPORTE POR PRODUCTO (inventario distribuido + ventas)
# ==================================================================
@admin_bp.route('/reporte/productos', methods=['GET'])
@requiere_login
@requiere_rol('admin')
def reporte_productos():
    """Inventario total por producto y su distribución entre sucursales,
    más unidades vendidas en el periodo. Responde '¿cuántos chocolates hay
    y cómo están repartidos?'."""
    dias = min(int(request.args.get('dias', 30)), 90)
    sucursales = sucursales_en_alcance(request.args.get('sucursal_id'))

    # --- Inventario actual (tabla productos) ---
    productos = {}  # nombre -> {stock_total, precio, por_sucursal:{}, bajo:bool}
    stmt = get_db().prepare(
        "SELECT nombre, precio, stock FROM productos WHERE sucursal_id = ?"
    )
    for s in sucursales:
        for row in get_db().execute(stmt, (s,)):
            p = productos.setdefault(row.nombre, {
                'nombre': row.nombre, 'precio': float(row.precio),
                'stock_total': 0, 'por_sucursal': {}, 'vendidos': 0
            })
            p['stock_total'] += row.stock
            p['por_sucursal'][s] = row.stock

    # --- Unidades vendidas en el periodo ---
    for v in iter_ventas(sucursales, dias):
        for item in (v.productos or []):
            nombre = item.get('nombre')
            if nombre in productos:
                productos[nombre]['vendidos'] += int(item.get('cantidad', 0))

    lista = sorted(productos.values(), key=lambda x: x['stock_total'], reverse=True)
    return jsonify({
        'periodo_dias': dias,
        'sucursales': sucursales,
        'productos': lista,
        'total_unidades_inventario': sum(p['stock_total'] for p in lista),
    })


# ==================================================================
# ALERTAS DE STOCK BAJO  (extra #1)
# ==================================================================
@admin_bp.route('/inventario/alertas', methods=['GET'])
@requiere_login
@requiere_rol('admin')
def alertas_stock():
    umbral = int(request.args.get('umbral', UMBRAL_STOCK_BAJO))
    sucursales = sucursales_en_alcance(request.args.get('sucursal_id'))
    stmt = get_db().prepare(
        "SELECT producto_id, nombre, stock FROM productos WHERE sucursal_id = ?"
    )
    alertas = []
    for s in sucursales:
        for row in get_db().execute(stmt, (s,)):
            if row.stock <= umbral:
                alertas.append({
                    'sucursal_id': s,
                    'producto_id': str(row.producto_id),
                    'nombre': row.nombre,
                    'stock': row.stock,
                })
    alertas.sort(key=lambda x: x['stock'])
    return jsonify({'umbral': umbral, 'total': len(alertas), 'alertas': alertas})


# ==================================================================
# CRUD PRODUCTOS
# ==================================================================
@admin_bp.route('/productos', methods=['GET'])
@requiere_login
@requiere_rol('admin')
def listar_productos():
    sucursales = sucursales_en_alcance(request.args.get('sucursal_id'))
    stmt = get_db().prepare(
        "SELECT producto_id, nombre, precio, stock FROM productos WHERE sucursal_id = ?"
    )
    productos = []
    for s in sucursales:
        for row in get_db().execute(stmt, (s,)):
            productos.append({
                'sucursal_id': s,
                'producto_id': str(row.producto_id),
                'nombre': row.nombre,
                'precio': float(row.precio),
                'stock': row.stock,
            })
    productos.sort(key=lambda x: (x['sucursal_id'], x['nombre']))
    return jsonify(productos)


@admin_bp.route('/producto', methods=['POST'])
@requiere_login
@requiere_rol('admin')
def crear_producto():
    d = request.get_json() or {}
    nombre = (d.get('nombre') or '').strip()
    try:
        precio = float(d.get('precio'))
        stock = int(d.get('stock'))
    except (TypeError, ValueError):
        return jsonify({'error': 'Precio o stock inválidos'}), 400
    if not nombre or precio < 0 or stock < 0:
        return jsonify({'error': 'Datos incompletos o inválidos'}), 400

    # destino: una sucursal, o "TODAS" (solo superadmin)
    destino = d.get('sucursal_id')
    if destino == 'TODAS' and es_superadmin():
        objetivo = list(SUCURSALES)
    else:
        if not es_superadmin():
            destino = session['usuario']['sucursal_id']
        if destino not in SUCURSALES:
            return jsonify({'error': 'Sucursal inválida'}), 400
        if not puede_gestionar(destino):
            return jsonify({'error': 'No puedes gestionar esa sucursal'}), 403
        objetivo = [destino]

    stmt = get_db().prepare(
        "INSERT INTO productos (sucursal_id, producto_id, nombre, precio, stock) "
        "VALUES (?, ?, ?, ?, ?)"
    )
    creados = []
    for s in objetivo:
        pid = uuid.uuid4()
        get_db().execute(stmt, (s, pid, nombre, precio, stock))
        creados.append({'sucursal_id': s, 'producto_id': str(pid)})

    registrar_auditoria('ALTA_PRODUCTO',
                        f"'{nombre}' (precio {precio}, stock {stock}) en {', '.join(objetivo)}",
                        objetivo[0] if len(objetivo) == 1 else 'GLOBAL')
    return jsonify({'mensaje': 'Producto(s) creado(s)', 'creados': creados}), 201


@admin_bp.route('/producto', methods=['PUT'])
@requiere_login
@requiere_rol('admin')
def editar_producto():
    d = request.get_json() or {}
    sucursal_id = d.get('sucursal_id')
    producto_id = d.get('producto_id')
    if not sucursal_id or not producto_id:
        return jsonify({'error': 'Falta sucursal_id o producto_id'}), 400
    if not puede_gestionar(sucursal_id):
        return jsonify({'error': 'No puedes gestionar esa sucursal'}), 403

    try:
        pid = uuid.UUID(producto_id)
    except ValueError:
        return jsonify({'error': 'producto_id inválido'}), 400

    sets, valores = [], []
    if d.get('nombre'):
        sets.append('nombre = %s'); valores.append(d['nombre'].strip())
    if d.get('precio') is not None:
        sets.append('precio = %s'); valores.append(float(d['precio']))
    if d.get('stock') is not None:
        sets.append('stock = %s'); valores.append(int(d['stock']))
    if not sets:
        return jsonify({'error': 'Nada que actualizar'}), 400

    valores += [sucursal_id, pid]
    get_db().execute(
        f"UPDATE productos SET {', '.join(sets)} WHERE sucursal_id = %s AND producto_id = %s",
        valores
    )
    registrar_auditoria('EDIT_PRODUCTO', f"{producto_id} en {sucursal_id}: {d}", sucursal_id)
    return jsonify({'mensaje': 'Producto actualizado'})


@admin_bp.route('/producto', methods=['DELETE'])
@requiere_login
@requiere_rol('admin')
def eliminar_producto():
    d = request.get_json() or {}
    sucursal_id = d.get('sucursal_id')
    producto_id = d.get('producto_id')
    if not sucursal_id or not producto_id:
        return jsonify({'error': 'Falta sucursal_id o producto_id'}), 400
    if not puede_gestionar(sucursal_id):
        return jsonify({'error': 'No puedes gestionar esa sucursal'}), 403
    try:
        pid = uuid.UUID(producto_id)
    except ValueError:
        return jsonify({'error': 'producto_id inválido'}), 400

    get_db().execute(
        "DELETE FROM productos WHERE sucursal_id = %s AND producto_id = %s",
        (sucursal_id, pid)
    )
    registrar_auditoria('BAJA_PRODUCTO', f"{producto_id} en {sucursal_id}", sucursal_id)
    return jsonify({'mensaje': 'Producto eliminado'})


# ==================================================================
# CRUD TRABAJADORES (usuarios)
# ==================================================================
@admin_bp.route('/usuarios', methods=['GET'])
@requiere_login
@requiere_rol('admin')
def listar_usuarios():
    sucursales = sucursales_en_alcance(request.args.get('sucursal_id'))
    stmt = get_db().prepare(
        "SELECT username, rol FROM usuarios WHERE sucursal_id = ?"
    )
    usuarios = []
    for s in sucursales:
        for row in get_db().execute(stmt, (s,)):
            usuarios.append({'sucursal_id': s, 'username': row.username, 'rol': row.rol})
    usuarios.sort(key=lambda x: (x['sucursal_id'], x['rol'], x['username']))
    return jsonify(usuarios)


@admin_bp.route('/usuario', methods=['POST'])
@requiere_login
@requiere_rol('admin')
def crear_usuario():
    d = request.get_json() or {}
    username = (d.get('username') or '').strip()
    password = d.get('password') or ''
    rol = d.get('rol', 'cajero')
    sucursal_id = d.get('sucursal_id') if es_superadmin() else session['usuario']['sucursal_id']

    if not username or not password:
        return jsonify({'error': 'Usuario y contraseña son obligatorios'}), 400
    if rol not in ('cajero', 'admin'):
        return jsonify({'error': 'Rol inválido (solo cajero o admin)'}), 400
    if sucursal_id not in SUCURSALES:
        return jsonify({'error': 'Sucursal inválida'}), 400
    if not puede_gestionar(sucursal_id):
        return jsonify({'error': 'No puedes gestionar esa sucursal'}), 403

    # ¿Ya existe?
    existe = get_db().execute(
        "SELECT username FROM usuarios WHERE sucursal_id = %s AND username = %s",
        (sucursal_id, username)
    ).one()
    if existe:
        return jsonify({'error': 'Ese usuario ya existe en la sucursal'}), 409

    pw_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    get_db().execute(
        "INSERT INTO usuarios (sucursal_id, username, password_hash, rol) VALUES (%s, %s, %s, %s)",
        (sucursal_id, username, pw_hash, rol)
    )
    registrar_auditoria('ALTA_USUARIO', f"{username} ({rol}) en {sucursal_id}", sucursal_id)
    return jsonify({'mensaje': 'Trabajador creado'}), 201


@admin_bp.route('/usuario', methods=['PUT'])
@requiere_login
@requiere_rol('admin')
def editar_usuario():
    """Cambia contraseña y/o nombre de usuario. Como (sucursal_id, username) es
    la PK, renombrar = borrar + insertar conservando hash y rol."""
    d = request.get_json() or {}
    sucursal_id = d.get('sucursal_id')
    username = (d.get('username') or '').strip()
    nuevo_username = (d.get('nuevo_username') or '').strip()
    nueva_password = d.get('nueva_password')

    if not sucursal_id or not username:
        return jsonify({'error': 'Falta sucursal_id o username'}), 400
    if not puede_gestionar(sucursal_id):
        return jsonify({'error': 'No puedes gestionar esa sucursal'}), 403

    actual = get_db().execute(
        "SELECT username, password_hash, rol FROM usuarios WHERE sucursal_id = %s AND username = %s",
        (sucursal_id, username)
    ).one()
    if not actual:
        return jsonify({'error': 'Usuario no encontrado'}), 404

    pw_hash = actual.password_hash
    if nueva_password:
        pw_hash = bcrypt.hashpw(nueva_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    cambios = []
    if nuevo_username and nuevo_username != username:
        # Verificar que el nuevo nombre no choque
        choque = get_db().execute(
            "SELECT username FROM usuarios WHERE sucursal_id = %s AND username = %s",
            (sucursal_id, nuevo_username)
        ).one()
        if choque:
            return jsonify({'error': 'El nuevo nombre ya está en uso'}), 409
        get_db().execute(
            "INSERT INTO usuarios (sucursal_id, username, password_hash, rol) VALUES (%s, %s, %s, %s)",
            (sucursal_id, nuevo_username, pw_hash, actual.rol)
        )
        get_db().execute(
            "DELETE FROM usuarios WHERE sucursal_id = %s AND username = %s",
            (sucursal_id, username)
        )
        cambios.append(f"nombre {username}->{nuevo_username}")
    elif nueva_password:
        get_db().execute(
            "UPDATE usuarios SET password_hash = %s WHERE sucursal_id = %s AND username = %s",
            (pw_hash, sucursal_id, username)
        )
    if nueva_password:
        cambios.append("contraseña")

    if not cambios:
        return jsonify({'error': 'Nada que actualizar'}), 400

    registrar_auditoria('EDIT_USUARIO', f"{username} en {sucursal_id}: {', '.join(cambios)}", sucursal_id)
    return jsonify({'mensaje': 'Trabajador actualizado'})


@admin_bp.route('/usuario', methods=['DELETE'])
@requiere_login
@requiere_rol('admin')
def eliminar_usuario():
    d = request.get_json() or {}
    sucursal_id = d.get('sucursal_id')
    username = (d.get('username') or '').strip()
    if not sucursal_id or not username:
        return jsonify({'error': 'Falta sucursal_id o username'}), 400
    if not puede_gestionar(sucursal_id):
        return jsonify({'error': 'No puedes gestionar esa sucursal'}), 403
    # Evitar que alguien se borre a sí mismo
    if sucursal_id == session['usuario']['sucursal_id'] and username == session['usuario']['username']:
        return jsonify({'error': 'No puedes eliminar tu propia cuenta'}), 400

    get_db().execute(
        "DELETE FROM usuarios WHERE sucursal_id = %s AND username = %s",
        (sucursal_id, username)
    )
    registrar_auditoria('BAJA_USUARIO', f"{username} en {sucursal_id}", sucursal_id)
    return jsonify({'mensaje': 'Trabajador eliminado'})


# ==================================================================
# BITÁCORA DE AUDITORÍA  (extra #2) — solo superadmin
# ==================================================================
@admin_bp.route('/auditoria', methods=['GET'])
@requiere_login
@requiere_rol('superadmin')
def ver_auditoria():
    limite = min(int(request.args.get('limite', 100)), 500)
    rows = get_db().execute(
        "SELECT ts, usuario, rol, sucursal_id, accion, detalle FROM auditoria WHERE scope = %s LIMIT %s",
        ('AUDIT', limite)
    )
    eventos = [{
        'ts': str(r.ts),
        'usuario': r.usuario,
        'rol': r.rol,
        'sucursal_id': r.sucursal_id,
        'accion': r.accion,
        'detalle': r.detalle,
    } for r in rows]
    return jsonify({'total': len(eventos), 'eventos': eventos})


# ==================================================================
# EXPORTACIÓN A CSV  (extra #3)
# ==================================================================
@admin_bp.route('/export/ventas.csv', methods=['GET'])
@requiere_login
@requiere_rol('admin')
def export_ventas_csv():
    dias = min(int(request.args.get('dias', 30)), 90)
    sucursales = sucursales_en_alcance(request.args.get('sucursal_id'))
    buffer = io.StringIO()
    w = csv.writer(buffer)
    w.writerow(['sucursal', 'fecha', 'hora', 'cajero', 'folio', 'productos', 'total'])
    for v in iter_ventas(sucursales, dias):
        prods = '; '.join(f"{p.get('cantidad')}x {p.get('nombre')}" for p in (v.productos or []))
        w.writerow([v.sucursal_id, str(v.fecha_bucket), str(v.timestamp_venta),
                    v.cajero, str(v.venta_id) if hasattr(v, 'venta_id') else '',
                    prods, float(v.total)])
    return Response(
        buffer.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=ventas.csv'}
    )


@admin_bp.route('/export/inventario.csv', methods=['GET'])
@requiere_login
@requiere_rol('admin')
def export_inventario_csv():
    sucursales = sucursales_en_alcance(request.args.get('sucursal_id'))
    stmt = get_db().prepare(
        "SELECT producto_id, nombre, precio, stock FROM productos WHERE sucursal_id = ?"
    )
    buffer = io.StringIO()
    w = csv.writer(buffer)
    w.writerow(['sucursal', 'producto_id', 'nombre', 'precio', 'stock'])
    for s in sucursales:
        for row in get_db().execute(stmt, (s,)):
            w.writerow([s, str(row.producto_id), row.nombre, float(row.precio), row.stock])
    return Response(
        buffer.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=inventario.csv'}
    )
