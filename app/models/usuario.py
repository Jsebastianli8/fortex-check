"""
app/models/usuario.py — Modelo de usuarios del sistema
Roles: admin_ti | rrhh | supervisor
"""
from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from app import db, login_manager


class Usuario(UserMixin, db.Model):
    __tablename__ = "usuarios"

    id           = db.Column(db.Integer, primary_key=True)
    username     = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email        = db.Column(db.String(120), unique=True, nullable=True)
    password_hash = db.Column(db.String(256), nullable=False)
    rol          = db.Column(db.Enum("admin_ti", "rrhh", "supervisor"), nullable=False, default="supervisor")
    activo       = db.Column(db.Boolean, default=True, nullable=False)
    created_at   = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_login   = db.Column(db.DateTime, nullable=True)

    # Relaciones
    logs = db.relationship("LogSistema", backref="usuario", lazy="dynamic")

    # ------------------------------------------------------------------ #
    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def es_admin(self) -> bool:
        return self.rol == "admin_ti"

    def puede_editar(self) -> bool:
        return self.rol in ("admin_ti", "rrhh")

    def to_dict(self) -> dict:
        return {
            "id":        self.id,
            "username":  self.username,
            "rol":       self.rol,
            "activo":    self.activo,
        }

    def __repr__(self):
        return f"<Usuario {self.username} [{self.rol}]>"


@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(Usuario, int(user_id))
