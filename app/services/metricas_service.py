"""
app/services/metricas_service.py — Motor de Indicadores y Métricas Operativas (Tesis)

Calcula automáticamente los indicadores clave de la investigación:
  - DS  = Disponibilidad del Servicio
  - TPR = Tiempo Promedio de Respuesta
  - II  = Índice de Impuntualidad
  - TA  = Tasa de Ausentismo
  - TPP = Tiempo de Procesamiento de Planilla
  - PRC = Porcentaje de Replicación Cloud

DISEÑO:
  - Las métricas de servidor (DS, TPR, PRC) se persisten en 'metricas_servidor'.
  - Las métricas de negocio (II, TA) se calculan on-the-fly desde 'asistencias'.
  - Los resultados se exponen como JSON para el Dashboard de tesis.
"""
import logging
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import func

from app import db
from app.models.empleado         import Empleado
from app.models.asistencia       import Asistencia
from app.models.horario          import Horario
from app.models.marcacion        import Marcacion
from app.models.metrica_servidor import MetricaServidor

log = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════
# 1. INDICADORES DE NEGOCIO (calculados on-the-fly)
# ═══════════════════════════════════════════════════════════════════════════

def CalcularIndicadoresNegocio(fecha_inicio: date, fecha_fin: date, area: str = "") -> dict:
    """
    Calcula los indicadores de negocio del Call Center para el rango dado.

    Returns:
        dict con:
          - indice_impuntualidad (II): % de personal con tardanza
          - tasa_ausentismo (TA): % de días de inasistencia vs programados
          - personal_tardanza (PT): conteo de empleados con al menos 1 tardanza
          - total_personal_activo (TPA): empleados activos en el período
          - total_dias_inasistencia (TDI): conteo de faltas
          - total_dias_programados (TDL): total de registros de asistencia esperados
          - presentes, tardanzas, faltas, justificados: conteos absolutos
    """
    # ── Base query con filtro de rango y área ─────────────────────
    base_filter = Asistencia.fecha.between(fecha_inicio, fecha_fin)

    # Total personal activo (empleados con al menos un registro en el rango)
    tpa_query = (
        db.session.query(func.count(func.distinct(Asistencia.empleado_id)))
        .filter(base_filter)
    )
    if area:
        tpa_query = tpa_query.join(Empleado).filter(Empleado.campana == area)
    total_personal_activo = tpa_query.scalar() or 0

    # Conteo de estados
    estado_query = (
        db.session.query(Asistencia.estado, func.count(Asistencia.id))
        .filter(base_filter)
    )
    if area:
        estado_query = estado_query.join(Empleado).filter(Empleado.campana == area)
    estados = dict(estado_query.group_by(Asistencia.estado).all())

    presentes    = estados.get("presente", 0)
    tardanzas    = estados.get("tardanza", 0)
    faltas       = estados.get("falta", 0)
    justificados = estados.get("justificado", 0)
    total_registros = sum(estados.values())

    # ── PT: Personal con Tardanza (empleados únicos con al menos 1 tardanza) ──
    pt_query = (
        db.session.query(func.count(func.distinct(Asistencia.empleado_id)))
        .filter(base_filter, Asistencia.estado == "tardanza")
    )
    if area:
        pt_query = pt_query.join(Empleado).filter(Empleado.campana == area)
    personal_tardanza = pt_query.scalar() or 0

    # ── II = (PT / TPA) * 100% ────────────────────────────────────
    indice_impuntualidad = round(
        (personal_tardanza / total_personal_activo * 100) if total_personal_activo else 0.0, 2
    )

    # ── TDI: Total Días de Inasistencia ───────────────────────────
    total_dias_inasistencia = faltas

    # ── TDL: Total Días Programados ───────────────────────────────
    # Se usa el total de registros generados (equivale a empleados×días con horario)
    total_dias_programados = total_registros

    # ── TA = (TDI / TDL) * 100% ──────────────────────────────────
    tasa_ausentismo = round(
        (total_dias_inasistencia / total_dias_programados * 100) if total_dias_programados else 0.0, 2
    )

    return {
        "indice_impuntualidad":     indice_impuntualidad,
        "tasa_ausentismo":         tasa_ausentismo,
        "personal_tardanza":       personal_tardanza,
        "total_personal_activo":   total_personal_activo,
        "total_dias_inasistencia": total_dias_inasistencia,
        "total_dias_programados":  total_dias_programados,
        "presentes":               presentes,
        "tardanzas":               tardanzas,
        "faltas":                  faltas,
        "justificados":            justificados,
        "total_registros":         total_registros,
    }


# ═══════════════════════════════════════════════════════════════════════════
# 2. INDICADORES DE SERVIDOR (persistidos en metricas_servidor)
# ═══════════════════════════════════════════════════════════════════════════

def ObtenerMetricasServidor(fecha_inicio: date, fecha_fin: date) -> dict:
    """
    Recupera las métricas del servidor para el rango dado.
    Agrega los valores de múltiples días en promedios/totales.

    Returns:
        dict con DS, TPR, PRC promediados y desglose diario.
    """
    metricas = (
        MetricaServidor.query
        .filter(MetricaServidor.fecha.between(fecha_inicio, fecha_fin))
        .order_by(MetricaServidor.fecha)
        .all()
    )

    if not metricas:
        return {
            "disponibilidad_servicio": 99.9,   # Default operacional
            "tiempo_promedio_respuesta": 0.0,
            "porcentaje_replicacion_cloud": 0.0,
            "horas_procesamiento_rrhh": 0.0,
            "dias_con_metricas": 0,
            "detalle_diario": [],
        }

    # Promedios ponderados
    total_activo = sum(m.tiempo_activo_seg for m in metricas)
    total_total  = sum(m.tiempo_total_seg for m in metricas)
    ds_prom = round((total_activo / total_total * 100) if total_total else 0.0, 2)

    total_resp   = sum(m.suma_tiempos_respuesta_ms for m in metricas)
    total_marc   = sum(m.total_marcados_exitosos for m in metricas)
    tpr_prom = round((total_resp / total_marc) if total_marc else 0.0, 2)

    total_lte = sum(m.logs_totales_local for m in metricas)
    total_lsr = sum(m.logs_replicados_supabase for m in metricas)
    prc_prom  = round((total_lsr / total_lte * 100) if total_lte else 0.0, 2)

    total_tpp = sum(m.horas_procesamiento_rrhh or 0 for m in metricas)

    return {
        "disponibilidad_servicio":      ds_prom,
        "tiempo_promedio_respuesta":    tpr_prom,
        "porcentaje_replicacion_cloud": prc_prom,
        "horas_procesamiento_rrhh":     round(total_tpp, 2),
        "dias_con_metricas":            len(metricas),
        "detalle_diario":               [m.to_dict() for m in metricas],
    }


def RegistrarMetricaMarcacion(fecha: date, tiempo_respuesta_ms: float,
                               replicado_supabase: bool = False):
    """
    Registra métricas de una marcación exitosa (acumula en el registro del día).

    Args:
        fecha: Fecha del evento
        tiempo_respuesta_ms: Tiempo que tomó procesar la marcación (en ms)
        replicado_supabase: Si el evento se replicó exitosamente a Supabase
    """
    metrica = MetricaServidor.query.filter_by(fecha=fecha).first()
    if metrica is None:
        metrica = MetricaServidor(fecha=fecha)
        db.session.add(metrica)

    metrica.suma_tiempos_respuesta_ms += tiempo_respuesta_ms
    metrica.total_marcados_exitosos   += 1
    metrica.logs_totales_local        += 1

    if replicado_supabase:
        metrica.logs_replicados_supabase += 1

    db.session.commit()


def ActualizarDisponibilidad(fecha: date, tiempo_activo_seg: int, tiempo_total_seg: int = 86400):
    """
    Actualiza la métrica de disponibilidad del servicio para un día.
    Llamado al final de la jornada o periódicamente.
    """
    metrica = MetricaServidor.query.filter_by(fecha=fecha).first()
    if metrica is None:
        metrica = MetricaServidor(fecha=fecha)
        db.session.add(metrica)

    metrica.tiempo_activo_seg = tiempo_activo_seg
    metrica.tiempo_total_seg  = tiempo_total_seg
    db.session.commit()


def RegistrarTiempoPlanilla(fecha: date, horas_invertidas: float):
    """
    Registra las horas invertidas por RRHH en el consolidación de asistencia.
    Permite contrastar Pre-test (manual) vs Post-test (sistema).
    """
    metrica = MetricaServidor.query.filter_by(fecha=fecha).first()
    if metrica is None:
        metrica = MetricaServidor(fecha=fecha)
        db.session.add(metrica)

    metrica.horas_procesamiento_rrhh = horas_invertidas
    db.session.commit()


# ═══════════════════════════════════════════════════════════════════════════
# 3. SNAPSHOT CONSOLIDADO (para el Dashboard de Tesis)
# ═══════════════════════════════════════════════════════════════════════════

def ObtenerSnapshotTesis(fecha_inicio: date, fecha_fin: date, area: str = "") -> dict:
    """
    Genera el snapshot consolidado de TODOS los indicadores operativos.
    Unifica indicadores de negocio + servidor en un solo diccionario.

    Indicadores incluidos:
      - DS  (Disponibilidad del Servicio)
      - TPR (Tiempo Promedio de Respuesta)
      - II  (Índice de Impuntualidad)
      - TA  (Tasa de Ausentismo)
      - PRC (Porcentaje de Replicación Cloud)
      - TPP (Tiempo de Procesamiento de Planilla)
    """
    negocio  = CalcularIndicadoresNegocio(fecha_inicio, fecha_fin, area)
    servidor = ObtenerMetricasServidor(fecha_inicio, fecha_fin)

    # Desglose de verificación biométrica (Huella vs Facial)
    desglose_bio = _DesgloseBiometrico(fecha_inicio, fecha_fin, area)

    return {
        # ── Indicadores de Negocio ────────────────────────────
        "indice_impuntualidad":     negocio["indice_impuntualidad"],
        "formula_ii":               f"II = ({negocio['personal_tardanza']} / {negocio['total_personal_activo']}) × 100 = {negocio['indice_impuntualidad']}%",
        "tasa_ausentismo":          negocio["tasa_ausentismo"],
        "formula_ta":               f"TA = ({negocio['total_dias_inasistencia']} / {negocio['total_dias_programados']}) × 100 = {negocio['tasa_ausentismo']}%",

        # ── Indicadores de Servidor ───────────────────────────
        "disponibilidad_servicio":      servidor["disponibilidad_servicio"],
        "formula_ds":                   f"DS = (Tiempo Activo / Tiempo Total) × 100 = {servidor['disponibilidad_servicio']}%",
        "tiempo_promedio_respuesta":    servidor["tiempo_promedio_respuesta"],
        "formula_tpr":                  f"TPR = Σ Tiempos / Total Marcados = {servidor['tiempo_promedio_respuesta']} ms",
        "porcentaje_replicacion_cloud": servidor["porcentaje_replicacion_cloud"],
        "formula_prc":                  f"PRC = (LSR / LTE) × 100 = {servidor['porcentaje_replicacion_cloud']}%",
        "horas_procesamiento_rrhh":     servidor["horas_procesamiento_rrhh"],

        # ── Datos de soporte ──────────────────────────────────
        "personal_tardanza":         negocio["personal_tardanza"],
        "total_personal_activo":     negocio["total_personal_activo"],
        "total_dias_inasistencia":   negocio["total_dias_inasistencia"],
        "total_dias_programados":    negocio["total_dias_programados"],
        "presentes":                 negocio["presentes"],
        "tardanzas":                 negocio["tardanzas"],
        "faltas":                    negocio["faltas"],
        "justificados":              negocio["justificados"],
        "dias_con_metricas":         servidor["dias_con_metricas"],

        # ── Desglose Biométrico (Huella vs Facial) ────────────
        "verificacion_huella":   desglose_bio.get("Huella", 0),
        "verificacion_facial":   desglose_bio.get("Facial", 0),
        "verificacion_total":    sum(desglose_bio.values()),
    }


def _DesgloseBiometrico(fecha_inicio: date, fecha_fin: date, area: str = "") -> dict:
    """
    Cuenta marcaciones por tipo de verificación biométrica (Huella/Facial).
    Utiliza el campo 'tipo_verificacion' de la tabla marcaciones.
    """
    from datetime import datetime
    inicio = datetime.combine(fecha_inicio, datetime.min.time())
    fin    = datetime.combine(fecha_fin, datetime.max.time())

    query = (
        db.session.query(
            Marcacion.tipo_verificacion,
            func.count(Marcacion.id)
        )
        .filter(Marcacion.timestamp_marcacion.between(inicio, fin))
        .filter(Marcacion.tipo_verificacion.isnot(None))
    )
    if area:
        query = query.join(Empleado).filter(Empleado.campana == area)

    resultado = dict(query.group_by(Marcacion.tipo_verificacion).all())
    return resultado
