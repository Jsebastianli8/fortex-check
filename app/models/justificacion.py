"""
app/models/justificacion.py — Archivos PDF de justificación de faltas/tardanzas
"""
from datetime import datetime, timezone
from app import db


class Justificacion(db.Model):
    __tablename__ = "justificaciones"

    id            = db.Column(db.Integer, primary_key=True)
    asistencia_id = db.Column(db.Integer, db.ForeignKey("asistencias.id", ondelete="CASCADE"), nullable=False, unique=True)
    empleado_id   = db.Column(db.Integer, db.ForeignKey("empleados.id",   ondelete="CASCADE"), nullable=False, index=True)
    tipo          = db.Column(db.Enum("constancia_medica", "permiso", "vacaciones", "otro"), nullable=False)
    descripcion   = db.Column(db.Text, nullable=True)
    archivo_nombre = db.Column(db.String(255), nullable=True)     # Nombre original del archivo
    archivo_path   = db.Column(db.String(500), nullable=True)     # Path relativo en uploads/
    subido_por_id  = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=True)
    created_at     = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # Relación with Usuario (quien subió el archivo)
    subido_por = db.relationship("Usuario", foreign_keys=[subido_por_id])

    def to_dict(self) -> dict:
        return {
            "id":            self.id,
            "asistencia_id": self.asistencia_id,
            "empleado_id":   self.empleado_id,
            "tipo":          self.tipo,
            "descripcion":   self.descripcion,
            "archivo":       self.archivo_nombre,
            "created_at":    self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f"<Justificacion asistencia={self.asistencia_id} tipo={self.tipo}>"
