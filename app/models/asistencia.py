"""
app/models/asistencia.py — Resultado procesado de la asistencia diaria por empleado
Índice en: fecha, empleado_id, campana para filtros rápidos del dashboard
"""
from datetime import datetime, timezone
from app import db


class Asistencia(db.Model):
    __tablename__ = "asistencias"
    __table_args__ = (
        db.Index("ix_asistencia_emp_fecha",   "empleado_id", "fecha"),
        db.Index("ix_asistencia_fecha",       "fecha"),
        db.UniqueConstraint("empleado_id", "fecha", name="uq_asistencia_emp_fecha"),
    )

    id               = db.Column(db.Integer, primary_key=True)
    empleado_id      = db.Column(db.Integer, db.ForeignKey("empleados.id", ondelete="CASCADE"), nullable=False)
    fecha            = db.Column(db.Date, nullable=False, index=True)

    # Estado calculado: presente | tardanza | falta | justificado | sin_horario
    estado           = db.Column(
        db.Enum("presente", "tardanza", "falta", "justificado", "sin_horario"),
        nullable=False, default="falta", index=True
    )
    minutos_retraso  = db.Column(db.Integer, nullable=True, default=0)
    descuento        = db.Column(db.Float, nullable=True, default=0.0)
    hora_entrada_real = db.Column(db.Time, nullable=True)
    hora_salida_real  = db.Column(db.Time, nullable=True)
    observacion       = db.Column(db.Text, nullable=True)

    # Referencias a las marcaciones que generaron este registro
    marcacion_entrada_id = db.Column(db.Integer, db.ForeignKey("marcaciones.id"), nullable=True)
    marcacion_salida_id  = db.Column(db.Integer, db.ForeignKey("marcaciones.id"), nullable=True)

    # Relación con justificación
    justificacion     = db.relationship("Justificacion", backref="asistencia", uselist=False, cascade="all, delete-orphan")

    updated_at        = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc),
                                               onupdate=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "id":              self.id,
            "empleado_id":     self.empleado_id,
            "fecha":           self.fecha.isoformat() if self.fecha else None,
            "estado":          self.estado,
            "minutos_retraso": self.minutos_retraso,
            "descuento":       self.descuento,
            "hora_entrada":    self.hora_entrada_real.strftime("%H:%M") if self.hora_entrada_real else None,
            "hora_salida":     self.hora_salida_real.strftime("%H:%M")  if self.hora_salida_real  else None,
            "observacion":     self.observacion,
        }

    def __repr__(self):
        return f"<Asistencia emp={self.empleado_id} fecha={self.fecha} estado={self.estado}>"
