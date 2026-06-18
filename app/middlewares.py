from functools import wraps
from flask import session, redirect, url_for, jsonify

def requiere_login(f):
    @wraps(f)
    def decorador(*args, **kwargs):
        if 'usuario' not in session:
            return jsonify({'error': 'No has iniciado sesión'}), 401
        return f(*args, **kwargs)
    return decorador

def requiere_rol(*roles):
    """Permite el acceso si el rol del usuario está en `roles`.
    El rol 'superadmin' siempre pasa (acceso global)."""
    def wrapper(f):
        @wraps(f)
        def decorador(*args, **kwargs):
            if 'usuario' not in session:
                return jsonify({'error': 'No has iniciado sesión'}), 401
            rol = session['usuario']['rol']
            if rol != 'superadmin' and rol not in roles:
                return jsonify({'error': 'No tienes permiso para esto'}), 403
            return f(*args, **kwargs)
        return decorador
    return wrapper