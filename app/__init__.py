"""
app/__init__.py — Application Factory
"""
import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from werkzeug.middleware.proxy_fix import ProxyFix

from app.config import config_by_name

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Inicia sesión para continuar."
login_manager.login_message_category = "warning"


def create_app(config_name: str = None) -> Flask:
    if config_name is None:
        config_name = os.environ.get("FLASK_ENV", "production" if os.environ.get("RAILWAY_ENVIRONMENT") else "default")

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config.from_object(config_by_name[config_name])

    # Compatibilidad con terminación SSL/HTTPS detrás del proxy inverso de Railway
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    # Extensiones
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    # Registrar modelos (necesario para migraciones)
    with app.app_context():
        from app.models import usuario, empleado, horario, marcacion, asistencia, justificacion, log_sistema, metrica_servidor  # noqa

    # Blueprints
    from app.controllers.auth_controller        import auth_bp
    from app.controllers.dashboard_controller   import dashboard_bp
    from app.controllers.empleado_controller    import empleado_bp
    from app.controllers.asistencia_controller  import asistencia_bp
    from app.controllers.archivo_controller     import archivo_bp
    from app.controllers.justificacion_controller import justificacion_bp
    from app.controllers.log_controller         import log_bp
    from app.controllers.api_biometrico_controller import api_bio_bp
    from app.controllers.metricas_controller      import metricas_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(empleado_bp)
    app.register_blueprint(asistencia_bp)
    app.register_blueprint(archivo_bp)
    app.register_blueprint(justificacion_bp)
    app.register_blueprint(log_bp)
    app.register_blueprint(api_bio_bp)
    app.register_blueprint(metricas_bp)

    # Filtros Jinja2 para formateo de fechas
    @app.template_filter("fecha_es")
    def fecha_es(value):
        if value is None:
            return "-"
        try:
            return value.strftime("%d/%m/%Y")
        except Exception:
            return str(value)

    @app.template_filter("hora_es")
    def hora_es(value):
        if value is None:
            return "-"
        try:
            return value.strftime("%H:%M")
        except Exception:
            return str(value)

    return app
