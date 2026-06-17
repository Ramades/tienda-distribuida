from flask import Blueprint, request, session, jsonify
import app as app_module
from app.middlewares import requiere_login, requiere_rol
from datetime import date

reportes_bp = Blueprint('reportes', __name__)

def get_db():
    return app_module.session

@reportes_bp.route('/reporte/sucursal', methods=['GET'])
@requiere_login
def reporte_sucursal():
    sucursal_id = session['usuario']['sucursal_id']
    fecha_bucket = date.today()

    filas = get_db().execute(
        "SELECT venta_id, cajero, productos, total, timestamp_venta FROM ventas WHERE sucursal_id = %s AND fecha_bucket = %s",
        (sucursal_id, fecha_bucket)
    )

    ventas = []
    for fila in filas:
        ventas.append({
            'folio': str(fila.venta_id),
            'cajero': fila.cajero,
            'productos': [dict(p) for p in fila.productos],
            'total': float(fila.total),
            'hora': str(fila.timestamp_venta)
        })

    return jsonify({
        'sucursal_id': sucursal_id,
        'fecha': str(fecha_bucket),
        'total_dia': sum(v['total'] for v in ventas),
        'ventas': ventas
    })

@reportes_bp.route('/reporte/admin', methods=['GET'])
@requiere_login
@requiere_rol('admin')
def reporte_admin():
    fecha_bucket = date.today()
    sucursales = [f'OXXO_0{i}' if i < 10 else f'OXXO_{i}' for i in range(1, 11)]

    resumen = []
    for sucursal_id in sucursales:
        filas = get_db().execute(
            "SELECT total FROM ventas WHERE sucursal_id = %s AND fecha_bucket = %s",
            (sucursal_id, fecha_bucket)
        )
        ventas = list(filas)
        total = sum(float(f.total) for f in ventas)
        resumen.append({
            'sucursal_id': sucursal_id,
            'num_ventas': len(ventas),
            'total_dia': total
        })

    return jsonify({
        'fecha': str(fecha_bucket),
        'sucursales': resumen,
        'total_general': sum(s['total_dia'] for s in resumen)
    })