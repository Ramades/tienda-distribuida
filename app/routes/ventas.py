from flask import Blueprint, request, session, jsonify
import app as app_module
from app.middlewares import requiere_login
import uuid
from datetime import date

ventas_bp = Blueprint('ventas', __name__)

def get_db():
    return app_module.session

@ventas_bp.route('/productos', methods=['GET'])
@requiere_login
def get_productos():
    sucursal_id = session['usuario']['sucursal_id']
    
    filas = get_db().execute(
        "SELECT producto_id, nombre, precio, stock FROM productos WHERE sucursal_id = %s",
        (sucursal_id,)
    )
    
    productos = []
    for fila in filas:
        productos.append({
            'producto_id': str(fila.producto_id),
            'nombre': fila.nombre,
            'precio': float(fila.precio),
            'stock': fila.stock
        })
    
    return jsonify(productos)

@ventas_bp.route('/venta', methods=['POST'])
@requiere_login
def registrar_venta():
    datos = request.get_json()
    productos = datos.get('productos', [])
    
    if not productos:
        return jsonify({'error': 'No hay productos en la venta'}), 400
    
    sucursal_id = session['usuario']['sucursal_id']
    cajero = session['usuario']['username']
    fecha_bucket = date.today()
    venta_id = uuid.uuid4()
    total = sum(float(p['precio']) * int(p['cantidad']) for p in productos)
    
    productos_cql = [
        {'nombre': p['nombre'], 'cantidad': str(p['cantidad']), 'precio': str(p['precio'])}
        for p in productos
    ]
    
    get_db().execute(
        """INSERT INTO ventas (sucursal_id, fecha_bucket, venta_id, cajero, productos, total, timestamp_venta)
        VALUES (%s, %s, %s, %s, %s, %s, toTimestamp(now()))""",
        (sucursal_id, fecha_bucket, venta_id, cajero, productos_cql, total)
    )
    
    return jsonify({
        'mensaje': 'Venta registrada',
        'folio': str(venta_id),
        'total': total,
        'sucursal_id': sucursal_id
    })