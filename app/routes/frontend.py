from flask import Blueprint, render_template, redirect, url_for, session
from functools import wraps

frontend_bp = Blueprint('frontend', __name__)

ROLES_ADMIN = ('admin', 'superadmin')


def requiere_login_web(f):
    """Igual que requiere_login del API, pero redirige a /login en vez de devolver JSON."""
    @wraps(f)
    def decorador(*args, **kwargs):
        if 'usuario' not in session:
            return redirect(url_for('frontend.login_view'))
        return f(*args, **kwargs)
    return decorador


def requiere_admin_web(f):
    @wraps(f)
    def decorador(*args, **kwargs):
        if 'usuario' not in session:
            return redirect(url_for('frontend.login_view'))
        if session['usuario']['rol'] not in ROLES_ADMIN:
            return redirect(url_for('frontend.ventas_view'))
        return f(*args, **kwargs)
    return decorador


def pantalla_inicial():
    """A dónde mandar a cada rol tras iniciar sesión."""
    rol = session['usuario']['rol']
    if rol in ROLES_ADMIN:
        return redirect(url_for('frontend.panel_view'))
    return redirect(url_for('frontend.ventas_view'))


@frontend_bp.route('/', methods=['GET'])
def index():
    return redirect(url_for('frontend.login_view'))


@frontend_bp.route('/login', methods=['GET'])
def login_view():
    if 'usuario' in session:
        return pantalla_inicial()
    return render_template('login.html')


@frontend_bp.route('/ventas', methods=['GET'])
@requiere_login_web
def ventas_view():
    return render_template('ventas.html')


@frontend_bp.route('/panel', methods=['GET'])
@requiere_admin_web
def panel_view():
    return render_template('panel.html')


@frontend_bp.route('/gestion', methods=['GET'])
@requiere_admin_web
def gestion_view():
    return render_template('gestion.html')


@frontend_bp.route('/auditoria', methods=['GET'])
@requiere_login_web
def auditoria_view():
    if session['usuario']['rol'] != 'superadmin':
        return pantalla_inicial()
    return render_template('auditoria.html')


@frontend_bp.route('/reportes', methods=['GET'])
@requiere_login_web
def reportes_view():
    if session['usuario']['rol'] in ROLES_ADMIN:
        return render_template('reporte_admin.html')
    return render_template('reporte_cajero.html')
