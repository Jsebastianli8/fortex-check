"""
app/models/empleado.py — Modelo de empleados
Índice en: dni (búsquedas frecuentes de biométrico)
"""
from datetime import datetime, timezone
from app import db


class Empleado(db.Model):
    __tablename__ = "empleados"
    __table_args__ = (
        db.Index("ix_empleado_dni_campana", "dni", "campana"),  # índice compuesto
    )

    id          = db.Column(db.Integer, primary_key=True)
    dni         = db.Column(db.String(15), unique=True, nullable=False, index=True)
    nombre      = db.Column(db.String(100), nullable=False)
    apellido    = db.Column(db.String(100), nullable=False)
    campana     = db.Column(db.String(100), nullable=False)          # campaña / área
    cargo       = db.Column(db.String(100), nullable=True)
    biometrico_id = db.Column(db.Integer, nullable=True, index=True) # ID en el dispositivo ZK
    activo      = db.Column(db.Boolean, default=True, nullable=False)
    fecha_ingreso = db.Column(db.Date, nullable=True)
    created_at  = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # Relaciones
    horarios       = db.relationship("Horario",       backref="empleado", lazy="dynamic", cascade="all, delete-orphan")
    marcaciones    = db.relationship("Marcacion",     backref="empleado", lazy="dynamic", cascade="all, delete-orphan")
    asistencias    = db.relationship("Asistencia",    backref="empleado", lazy="dynamic", cascade="all, delete-orphan")
    justificaciones = db.relationship("Justificacion", backref="empleado", lazy="dynamic", cascade="all, delete-orphan")

    @property
    def nombre_completo(self) -> str:
        return f"{self.apellido}, {self.nombre}"

    def to_dict(self) -> dict:
        return {
            "id":       self.id,
            "dni":      self.dni,
            "nombre":   self.nombre,
            "apellido": self.apellido,
            "campana":  self.campana,
            "cargo":    self.cargo,
            "activo":   self.activo,
        }

    def __repr__(self):
        return f"<Empleado {self.dni} — {self.nombre_completo}>"
