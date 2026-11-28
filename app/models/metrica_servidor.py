"""
app/models/metrica_servidor.py — Métricas del servidor y operativas (Tesis)

Registra indicadores clave para la investigación:
  - Disponibilidad del Servicio (DS)
  - Tiempo Promedio de Respuesta (TPR)
  - Porcentaje de Replicación Cloud (PRC)
  - Tiempo de Procesamiento de Planilla (TPP)

Cada registro representa un corte temporal (snapshot diario o bajo demanda).
"""
from datetime import datetime, timezone
from app import db


class MetricaServidor(db.Model):
    __tablename__ = "metricas_servidor"
    __table_args__ = (
        db.Index("ix_metrica_fecha", "fecha"),
    )

    id                    = db.Column(db.Integer, primary_key=True)
    fecha                 = db.Column(db.Date, nullable=False, unique=True)

    # ── Disponibilidad del Servicio (DS) ──────────────────────────
    # DS = (tiempo_activo_seg / tiempo_total_seg) * 100
    tiempo_activo_seg     = db.Column(db.Integer, nullable=False, default=0)
    tiempo_total_seg      = db.Column(db.Integer, nullable=False, default=86400)  # 24h por defecto

    # ── Tiempo Promedio de Respuesta (TPR) ────────────────────────
    # TPR = suma_tiempos_respuesta_ms / total_marcados_exitosos
    suma_tiempos_respuesta_ms = db.Column(db.Float, nullable=False, default=0.0)
    total_marcados_exitosos   = db.Column(db.Integer, nullable=False, default=0)

    # ── Replicación Cloud (PRC) ───────────────────────────────────
    # PRC = (logs_replicados_supabase / logs_totales_local) * 100
    logs_totales_local        = db.Column(db.Integer, nullable=False, default=0)   # LTE
    logs_replicados_supabase  = db.Column(db.Integer, nullable=False, default=0)   # LSR

    # ── Tiempo de Procesamiento de Planilla (TPP) ─────────────────
    # Horas invertidas por RRHH en procesar planilla (manual vs sistema)
    horas_procesamiento_rrhh  = db.Column(db.Float, nullable=True, default=0.0)   # HIP

    # ── Timestamps ────────────────────────────────────────────────
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc),
                                        onupdate=lambda: datetime.now(timezone.utc))

    # ── Propiedades calculadas ────────────────────────────────────

    @property
    def disponibilidad_servicio(self) -> float:
        """DS = (Tiempo Activo / Tiempo Total) * 100%"""
        if self.tiempo_total_seg == 0:
            return 0.0
        return round((self.tiempo_activo_seg / self.tiempo_total_seg) * 100, 2)

    @property
    def tiempo_promedio_respuesta(self) -> float:
        """TPR = Σ Tiempos de Respuesta / Total de Marcados Exitosos (en ms)"""
        if self.total_marcados_exitosos == 0:
            return 0.0
        return round(self.suma_tiempos_respuesta_ms / self.total_marcados_exitosos, 2)

    @property
    def porcentaje_replicacion_cloud(self) -> float:
        """PRC = (LSR / LTE) * 100%"""
        if self.logs_totales_local == 0:
            return 0.0
        return round((self.logs_replicados_supabase / self.logs_totales_local) * 100, 2)

    def to_dict(self) -> dict:
        return {
            "id":                       self.id,
            "fecha":                    self.fecha.isoformat() if self.fecha else None,
            "tiempo_activo_seg":        self.tiempo_activo_seg,
            "tiempo_total_seg":         self.tiempo_total_seg,
            "disponibilidad_servicio":  self.disponibilidad_servicio,
            "suma_tiempos_respuesta_ms": self.suma_tiempos_respuesta_ms,
            "total_marcados_exitosos":  self.total_marcados_exitosos,
            "tiempo_promedio_respuesta": self.tiempo_promedio_respuesta,
            "logs_totales_local":       self.logs_totales_local,
            "logs_replicados_supabase": self.logs_replicados_supabase,
            "porcentaje_replicacion":   self.porcentaje_replicacion_cloud,
            "horas_procesamiento_rrhh": self.horas_procesamiento_rrhh,
        }

    def __repr__(self):
        return f"<MetricaServidor fecha={self.fecha} DS={self.disponibilidad_servicio}% PRC={self.porcentaje_replicacion_cloud}%>"
