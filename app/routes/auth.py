from flask import Blueprint, request, session, jsonify
import bcrypt
import app as app_module

auth_bp = Blueprint('auth', __name__)

def get_db():
    return app_module.session

@auth_bp.route('/login', methods=['POST'])
def login():
    datos = request.get_json()
    sucursal_id = datos.get('sucursal_id')
    username = datos.get('username')
    password = datos.get('password')

    if not sucursal_id or not username or not password:
        return jsonify({'error': 'Faltan datos'}), 400

    fila = get_db().execute(
        "SELECT username, password_hash, rol FROM usuarios WHERE sucursal_id = %s AND username = %s",
        (sucursal_id, username)
    ).one()

    if not fila:
        return jsonify({'error': 'Usuario no encontrado'}), 404

    if bcrypt.checkpw(password.encode('utf-8'), fila.password_hash.encode('utf-8')):
        session['usuario'] = {
            'username': fila.username,
            'sucursal_id': sucursal_id,
            'rol': fila.rol
        }
        return jsonify({'mensaje': 'Login exitoso', 'rol': fila.rol, 'sucursal_id': sucursal_id})
    else:
        return jsonify({'error': 'Contraseña incorrecta'}), 401

@auth_bp.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'mensaje': 'Sesión cerrada'})