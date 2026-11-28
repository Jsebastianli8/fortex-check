"""
app/config.py — Configuraciones de la aplicación
"""
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Seguridad y Sesiones
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-prod")
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_DURATION = 86400 * 30

    # Base de Datos MySQL optimizada (compatible con entorno local y Railway / Producción)
    mysql_url = os.environ.get("MYSQL_URL") or os.environ.get("DATABASE_URL")
    if mysql_url:
        # Asegurar dialecto mysql+pymysql para SQLAlchemy
        if mysql_url.startswith("mysql://"):
            mysql_url = mysql_url.replace("mysql://", "mysql+pymysql://", 1)
        if "charset=" not in mysql_url:
            separator = "&" if "?" in mysql_url else "?"
            mysql_url = f"{mysql_url}{separator}charset=utf8mb4"
        SQLALCHEMY_DATABASE_URI = mysql_url
    else:
        DB_HOST     = os.environ.get("MYSQLHOST") or os.environ.get("DB_HOST", "localhost")
        DB_PORT     = os.environ.get("MYSQLPORT") or os.environ.get("DB_PORT", "3306")
        DB_USER     = os.environ.get("MYSQLUSER") or os.environ.get("DB_USER", "root")
        DB_PASSWORD = os.environ.get("MYSQLPASSWORD") or os.environ.get("DB_PASSWORD", "")
        DB_NAME     = os.environ.get("MYSQLDATABASE") or os.environ.get("DB_NAME", "fortex_check")

        SQLALCHEMY_DATABASE_URI = (
            f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}"
            f"@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
        )

    # Pool optimizado
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_size": 10,
        "max_overflow": 20,
        "pool_pre_ping": True,
        "pool_recycle": 3600,
    }
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = False

    # Biométrico ZKTeco
    ZK_IP      = os.environ.get("ZK_IP", "192.168.1.230")
    ZK_PORT    = int(os.environ.get("ZK_PORT", 4370))
    ZK_TIMEOUT = int(os.environ.get("ZK_TIMEOUT", 5))

    # Uploads
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", 16)) * 1024 * 1024
    UPLOAD_FOLDER      = os.path.join(os.path.dirname(__file__), "static", "uploads")
    ALLOWED_EXTENSIONS = {"csv", "txt", "pdf"}

    # Lógica de negocio
    TOLERANCIA_MINUTOS = 10

    # Supabase (Replicación Cloud)
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
    SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")

class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_ECHO = False

class ProductionConfig(Config):
    DEBUG = False
    WTF_CSRF_ENABLED = True

config_by_name = {
    "development": DevelopmentConfig,
    "production":  ProductionConfig,
    "default":     DevelopmentConfig,
}
