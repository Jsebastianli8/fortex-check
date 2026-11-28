"""
app/models/marcacion.py — Marcaciones brutas del biométrico
Índice en: (empleado_id, timestamp_marcacion) para el cruce optimizado
"""
from datetime import datetime, timezone
from app import db


class Marcacion(db.Model):
    __tablename__ = "marcaciones"
    __table_args__ = (
        db.Index("ix_marcacion_emp_ts", "empleado_id", "timestamp_marcacion"),
        db.Index("ix_marcacion_ts",     "timestamp_marcacion"),
    )

    id                  = db.Column(db.Integer, primary_key=True)
    empleado_id         = db.Column(db.Integer, db.ForeignKey("empleados.id", ondelete="CASCADE"), nullable=False)
    timestamp_marcacion = db.Column(db.DateTime, nullable=False)
    tipo                = db.Column(db.Enum("entrada", "salida", "desconocido"), nullable=False, default="desconocido")
    fuente              = db.Column(db.Enum("biometrico", "csv", "manual"), nullable=False, default="biometrico")
    biometrico_id       = db.Column(db.Integer, nullable=True)   # UID del log en el dispositivo ZK
    tipo_verificacion   = db.Column(db.Enum("Huella", "Facial"), nullable=True)  # Medio biométrico de verificación
    created_at          = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    procesado           = db.Column(db.Boolean, default=False, index=True)  # Flag: ya cruzado con horario

    def to_dict(self) -> dict:
        return {
            "id":                self.id,
            "empleado_id":       self.empleado_id,
            "timestamp":         self.timestamp_marcacion.isoformat() if self.timestamp_marcacion else None,
            "tipo":              self.tipo,
            "fuente":            self.fuente,
            "tipo_verificacion": self.tipo_verificacion,
            "procesado":         self.procesado,
        }

    def __repr__(self):
        return f"<Marcacion emp={self.empleado_id} ts={self.timestamp_marcacion} tipo={self.tipo}>"
