from app import app, init_db
from app.routes.frontend import frontend_bp
from app.routes.admin import admin_bp, ensure_admin_schema

app.register_blueprint(frontend_bp)
app.register_blueprint(admin_bp)

init_db()
ensure_admin_schema()

if __name__ == '__main__':
    app.run(debug=True, port=5000, use_reloader=False)