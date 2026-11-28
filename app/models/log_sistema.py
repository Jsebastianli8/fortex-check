"""
app/models/log_sistema.py — Auditoría completa del sistema
Registra: valor_anterior y valor_nuevo como JSON para máxima flexibilidad
"""
from datetime import datetime, timezone
from app import db


class LogSistema(db.Model):
    __tablename__ = "logs_sistema"
    __table_args__ = (
        db.Index("ix_log_timestamp",   "timestamp"),
        db.Index("ix_log_usuario_acc", "usuario_id", "accion"),
    )

    id              = db.Column(db.Integer, primary_key=True)
    usuario_id      = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    accion          = db.Column(
        db.Enum("LOGIN", "LOGOUT", "MODIFICACION", "CARGA_ARCHIVO",
                "NUEVA_JUSTIFICACION", "ELIMINAR", "CREAR",
                "IMPORTACION_EXCEL", "MARCACION_API"),
        nullable=False, index=True
    )
    descripcion     = db.Column(db.Text, nullable=False)            # Texto legible para humanos
    valor_anterior  = db.Column(db.JSON, nullable=True)            # Estado antes del cambio
    valor_nuevo     = db.Column(db.JSON, nullable=True)            # Estado después del cambio
    ip_origen       = db.Column(db.String(45), nullable=True)      # IPv4 o IPv6
    entidad         = db.Column(db.String(50), nullable=True)      # Tabla afectada (asistencias, empleados…)
    entidad_id      = db.Column(db.Integer, nullable=True)         # ID del registro afectado
    timestamp       = db.Column(db.DateTime, nullable=False,
                                default=lambda: datetime.now(timezone.utc), index=True)

    def to_dict(self) -> dict:
        return {
            "id":             self.id,
            "usuario_id":     self.usuario_id,
            "usuario":        self.usuario.username if self.usuario else "sistema",
            "accion":         self.accion,
            "descripcion":    self.descripcion,
            "valor_anterior": self.valor_anterior,
            "valor_nuevo":    self.valor_nuevo,
            "ip_origen":      self.ip_origen,
            "entidad":        self.entidad,
            "entidad_id":     self.entidad_id,
            "timestamp":      self.timestamp.isoformat() if self.timestamp else None,
        }

    def __repr__(self):
        return f"<Log {self.accion} usuario={self.usuario_id} ts={self.timestamp}>"
