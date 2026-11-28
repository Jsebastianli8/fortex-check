"""
app/models/horario.py — Horarios asignados por empleado
"""
from app import db


DIAS_SEMANA = {
    0: "Lunes", 1: "Martes", 2: "Miércoles",
    3: "Jueves", 4: "Viernes", 5: "Sábado", 6: "Domingo",
}


class Horario(db.Model):
    __tablename__ = "horarios"
    __table_args__ = (
        db.UniqueConstraint("empleado_id", "dia_semana", name="uq_horario_empleado_dia"),
    )

    id                 = db.Column(db.Integer, primary_key=True)
    empleado_id        = db.Column(db.Integer, db.ForeignKey("empleados.id", ondelete="CASCADE"), nullable=False, index=True)
    dia_semana         = db.Column(db.Integer, nullable=False)          # 0=Lunes…6=Domingo
    hora_entrada       = db.Column(db.Time, nullable=False)
    hora_salida        = db.Column(db.Time, nullable=False)
    tolerancia_minutos = db.Column(db.Integer, nullable=False, default=10)
    activo             = db.Column(db.Boolean, default=True)

    @property
    def dia_nombre(self) -> str:
        return DIAS_SEMANA.get(self.dia_semana, str(self.dia_semana))

    def to_dict(self) -> dict:
        return {
            "id":           self.id,
            "empleado_id":  self.empleado_id,
            "dia_semana":   self.dia_semana,
            "dia_nombre":   self.dia_nombre,
            "hora_entrada": self.hora_entrada.strftime("%H:%M") if self.hora_entrada else None,
            "hora_salida":  self.hora_salida.strftime("%H:%M")  if self.hora_salida  else None,
            "tolerancia":   self.tolerancia_minutos,
        }

    def __repr__(self):
        return f"<Horario emp={self.empleado_id} día={self.dia_nombre}>"
