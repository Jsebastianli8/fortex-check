"""
app/controllers/dashboard_controller.py â€” KPIs y datos para grÃ¡ficos Chart.js con filtros dinÃ¡micos por rango de fecha
                                          + Dashboards RBAC: /dashboard/rrhh y /dashboard/soporte
"""
from datetime import date, datetime
import logging
import time

from flask import Blueprint, render_template, jsonify, request, redirect, url_for
from flask_login import login_required, current_user
from sqlalchemy import func, extract

from app import db
from app.models.asistencia import Asistencia
from app.models.empleado   import Empleado
from app.models.marcacion  import Marcacion
from app.services import metricas_service
from app.services.SupabaseService import SupabaseService, replicar_asistencia_supabase
from app.utils.decorators import role_required

log = logging.getLogger(__name__)

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/")


@dashboard_bp.route("/")
@dashboard_bp.route("/dashboard")
@login_required
def index():
    hoy = date.today()
    return render_template("dashboard/index.html", hoy=hoy)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# DASHBOARD RRHH â€” Acceso: admin_ti, rrhh
# Listado de asistencias en tiempo real (Huella/Facial), II, TA
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@dashboard_bp.route("/dashboard/rrhh")
@login_required
@role_required("admin_ti", "rrhh")
def dashboard_rrhh():
    """Renderiza el Dashboard de RRHH con indicadores de negocio."""
    hoy = date.today()
    return render_template("dashboard/rrhh.html", hoy=hoy)


@dashboard_bp.route("/api/dashboard/rrhh/asistencias_tiempo_real")
@login_required
@role_required("admin_ti", "rrhh")
def api_rrhh_asistencias_realtime():
    """
    Retorna las Ãºltimas N marcaciones del dÃ­a, diferenciando Huella y Facial.
    Query params: limit (default 50)
    """
    hoy = date.today()
    limit = request.args.get("limit", 50, type=int)

    inicio_dia = datetime.combine(hoy, datetime.min.time())
    fin_dia    = datetime.combine(hoy, datetime.max.time())

    marcaciones = (
        db.session.query(
            Marcacion.id,
            Marcacion.timestamp_marcacion,
            Marcacion.tipo,
            Marcacion.tipo_verificacion,
            Marcacion.fuente,
            Empleado.nombre,
            Empleado.apellido,
            Empleado.dni,
            Empleado.campana,
        )
        .join(Empleado, Marcacion.empleado_id == Empleado.id)
        .filter(Marcacion.timestamp_marcacion.between(inicio_dia, fin_dia))
        .order_by(Marcacion.timestamp_marcacion.desc())
        .limit(limit)
        .all()
    )

    data = []
    for m in marcaciones:
        data.append({
            "id":                m.id,
            "timestamp":         m.timestamp_marcacion.strftime("%H:%M:%S"),
            "tipo_marca":        m.tipo,
            "tipo_verificacion": m.tipo_verificacion or "N/A",
            "fuente":            m.fuente,
            "empleado":          f"{m.apellido}, {m.nombre}",
            "dni":               m.dni,
            "campana":           m.campana,
        })

    return jsonify({"ok": True, "data": data, "total": len(data)})


@dashboard_bp.route("/api/dashboard/rrhh/indicadores")
@login_required
@role_required("admin_ti", "rrhh")
def api_rrhh_indicadores():
    """
    Indicadores de negocio (II, TA) + desglose biomÃ©trico para el Dashboard RRHH.
    Query params: desde, hasta, area (opcionales)
    """
    desde = request.args.get("desde", "")
    hasta = request.args.get("hasta", "")
    area  = request.args.get("area", "")

    try:
        fi = date.fromisoformat(desde) if desde else date.today()
        ff = date.fromisoformat(hasta) if hasta else date.today()
    except ValueError:
        fi = ff = date.today()

    negocio = metricas_service.CalcularIndicadoresNegocio(fi, ff, area)

    # Desglose Huella vs Facial
    inicio = datetime.combine(fi, datetime.min.time())
    fin    = datetime.combine(ff, datetime.max.time())

    query_bio = (
        db.session.query(Marcacion.tipo_verificacion, func.count(Marcacion.id))
        .filter(Marcacion.timestamp_marcacion.between(inicio, fin))
        .filter(Marcacion.tipo_verificacion.isnot(None))
    )
    if area:
        query_bio = query_bio.join(Empleado).filter(Empleado.campana == area)

    desglose = dict(query_bio.group_by(Marcacion.tipo_verificacion).all())

    return jsonify({
        **negocio,
        "verificacion_huella": desglose.get("Huella", 0),
        "verificacion_facial": desglose.get("Facial", 0),
        "rango": {"desde": fi.isoformat(), "hasta": ff.isoformat()},
    })


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# DASHBOARD SOPORTE â€” Acceso: admin_ti
# Modulo de Operaciones Tecnicas: Disponibilidad y Telemetria
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@dashboard_bp.route("/dashboard/soporte")
@login_required
@role_required("admin_ti")
def dashboard_soporte():
    """Renderiza el Dashboard de Soporte TÃ©cnico."""
    hoy = date.today()
    return render_template("dashboard/soporte.html", hoy=hoy)


@dashboard_bp.route("/api/dashboard/soporte/metricas")
@login_required
@role_required("admin_ti")
def api_soporte_metricas():
    """
    MÃ©tricas del servidor: DS, TPR, PRC con detalle diario.
    Query params: desde, hasta (opcionales)
    """
    desde = request.args.get("desde", "")
    hasta = request.args.get("hasta", "")

    try:
        fi = date.fromisoformat(desde) if desde else date.today()
        ff = date.fromisoformat(hasta) if hasta else date.today()
    except ValueError:
        fi = ff = date.today()

    servidor = metricas_service.ObtenerMetricasServidor(fi, ff)
    servidor["rango"] = {"desde": fi.isoformat(), "hasta": ff.isoformat()}
    return jsonify(servidor)


@dashboard_bp.route("/api/dashboard/soporte/registrar_marcacion", methods=["POST"])
@login_required
@role_required("admin_ti")
def api_soporte_registrar_marcacion():
    """
    Registro directo de marcación biométrica para validación de enlace.
    Procesa la marcación mediante el pipeline transaccional de producción.

    Body JSON: { dni, timestamp, tipo_verificacion }
    """
    data = request.get_json(silent=True) or {}
    dni               = str(data.get("dni", "")).strip()
    timestamp_str     = str(data.get("timestamp", "")).strip()
    tipo_verificacion = str(data.get("tipo_verificacion", "Huella")).strip()

    if not dni:
        return jsonify({"ok": False, "error": "DNI es obligatorio para el registro."}), 400

    # Si no se proporciona timestamp, usar ahora
    if not timestamp_str:
        ts = datetime.now()
    else:
        try:
            ts = datetime.fromisoformat(timestamp_str)
        except ValueError:
            return jsonify({"ok": False, "error": f"Timestamp invÃ¡lido: '{timestamp_str}'"}), 400

    if tipo_verificacion not in ("Huella", "Facial"):
        tipo_verificacion = "Huella"

    # Buscar empleado
    empleado = Empleado.query.filter_by(dni=dni, activo=True).first()
    if not empleado:
        return jsonify({"ok": False, "error": f"Empleado con DNI '{dni}' no encontrado."}), 404

    # Determinar tipo (entrada/salida)
    hoy = ts.date()
    inicio_dia = datetime.combine(hoy, datetime.min.time())
    fin_dia    = datetime.combine(hoy, datetime.max.time())

    marcaciones_hoy = (
        Marcacion.query
        .filter(
            Marcacion.empleado_id == empleado.id,
            Marcacion.timestamp_marcacion.between(inicio_dia, fin_dia),
        )
        .count()
    )
    tipo_marca = "entrada" if marcaciones_hoy % 2 == 0 else "salida"

    # Registro de transaccion biometrica en almacenamiento primario
    t_inicio = time.time()

    marcacion = Marcacion(
        empleado_id=empleado.id,
        timestamp_marcacion=ts,
        tipo=tipo_marca,
        fuente="manual",  # Se marca como manual para diferenciarse
        biometrico_id=empleado.biometrico_id,
        tipo_verificacion=tipo_verificacion,
    )
    db.session.add(marcacion)
    db.session.commit()

    # â”€â”€ ReplicaciÃ³n hacia Supabase (Best-effort / Resiliente) â”€â”€â”€
    replicado_exitoso = False
    try:
        payload_supa = {
            "EmpleadoId": empleado.id,
            "BiometricoId": empleado.biometrico_id,
            "FechaHora": ts.isoformat(),
            "TipoEvento": tipo_marca,
            "TipoVerificacion": tipo_verificacion,
            "DNI": empleado.dni,
            "empleado_id": empleado.id,
            "timestamp_marcacion": ts.isoformat(),
            "tipo": tipo_marca,
            "fuente": "manual",
            "tipo_verificacion": tipo_verificacion,
        }
        # EnvÃ­o con fallback seguro para no comprometer el flujo principal si Supabase falla
        replicado_exitoso = replicar_asistencia_supabase(payload_supa)
    except Exception as e:
        log.warning(f"[Dashboard Soporte] Error en sincronizaciÃ³n con Supabase (best-effort): {e}")
        replicado_exitoso = False

    t_fin = time.time()
    tiempo_ms = round((t_fin - t_inicio) * 1000, 2)

    # Registrar mÃ©trica del servidor
    try:
        metricas_service.RegistrarMetricaMarcacion(
            fecha=hoy,
            tiempo_respuesta_ms=tiempo_ms,
            replicado_supabase=replicado_exitoso,
        )
    except Exception as e:
        log.warning(f"[Dashboard Soporte] Error registrando mÃ©tricas: {e}")

    return jsonify({
        "ok":                  True,
        "marcacion_id":        marcacion.id,
        "empleado":            empleado.nombre_completo,
        "tipo_marca":          tipo_marca,
        "tipo_verificacion":   tipo_verificacion,
        "timestamp":           ts.isoformat(),
        "tiempo_respuesta_ms": tiempo_ms,
        "replicado_cloud":     replicado_exitoso,
        "transmision_directa":   True,
    }), 201




# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# API endpoints para Chart.js (responden JSON) con soporte de rango
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@dashboard_bp.route("/api/dashboard/kpis")
@login_required
def api_kpis():
    fecha_inicio = request.args.get("desde", "")
    fecha_fin    = request.args.get("hasta", "")
    area         = request.args.get("area",         "")

    if not fecha_inicio:
        fecha_inicio = "2026-07-01"
    if not fecha_fin:
        fecha_fin = "2026-07-08"

    try:
        fi = date.fromisoformat(fecha_inicio)
        ff = date.fromisoformat(fecha_fin)
    except ValueError:
        fi = date(2026, 7, 1)
        ff = date(2026, 7, 8)

    return jsonify(_calcular_kpis_rango(fi, ff, area))


@dashboard_bp.route("/api/dashboard/tendencia_tardanzas")
@login_required
def api_tendencia_tardanzas():
    fecha_inicio = request.args.get("desde", "")
    fecha_fin    = request.args.get("hasta", "")
    area         = request.args.get("area",         "")

    if not fecha_inicio:
        fecha_inicio = "2026-07-01"
    if not fecha_fin:
        fecha_fin = "2026-07-08"

    try:
        fi = date.fromisoformat(fecha_inicio)
        ff = date.fromisoformat(fecha_fin)
    except ValueError:
        fi = date(2026, 7, 1)
        ff = date(2026, 7, 8)

    query = (
        db.session.query(Asistencia.fecha, func.count(Asistencia.id))
        .filter(Asistencia.fecha.between(fi, ff))
        .filter(Asistencia.estado == "tardanza")
    )
    if area:
        query = query.join(Empleado).filter(Empleado.campana == area)

    filas = query.group_by(Asistencia.fecha).order_by(Asistencia.fecha).all()

    # Formatear etiquetas de dÃ­as
    labels = [f.fecha.strftime('%d/%m') for f in filas]
    data   = [f[1] for f in filas]

    return jsonify({
        "labels": labels,
        "data": data
    })


@dashboard_bp.route("/api/dashboard/distribucion_descuentos")
@login_required
def api_distribucion_descuentos():
    fecha_inicio = request.args.get("desde", "")
    fecha_fin    = request.args.get("hasta", "")
    area         = request.args.get("area",         "")

    if not fecha_inicio:
        fecha_inicio = "2026-07-01"
    if not fecha_fin:
        fecha_fin = "2026-07-08"

    try:
        fi = date.fromisoformat(fecha_inicio)
        ff = date.fromisoformat(fecha_fin)
    except ValueError:
        fi = date(2026, 7, 1)
        ff = date(2026, 7, 8)

    query = (
        db.session.query(Empleado.campana, func.count(Asistencia.id))
        .join(Empleado)
        .filter(Asistencia.fecha.between(fi, ff))
        .filter(Asistencia.estado == "tardanza")
    )
    if area:
        query = query.filter(Empleado.campana == area)

    filas = query.group_by(Empleado.campana).all()

    total_tardanzas = sum(f[1] for f in filas if f[1] is not None)

    labels = [f[0] for f in filas]
    data   = [round(f[1] / total_tardanzas * 100, 1) if total_tardanzas else 0 for f in filas]

    return jsonify({
        "labels": labels,
        "data": data
    })


@dashboard_bp.route("/api/dashboard/top_criticos")
@login_required
def api_top_criticos():
    fecha_inicio = request.args.get("desde", "")
    fecha_fin    = request.args.get("hasta", "")
    area         = request.args.get("area",         "")

    if not fecha_inicio:
        fecha_inicio = "2026-07-01"
    if not fecha_fin:
        fecha_fin = "2026-07-08"

    try:
        fi = date.fromisoformat(fecha_inicio)
        ff = date.fromisoformat(fecha_fin)
    except ValueError:
        fi = date(2026, 7, 1)
        ff = date(2026, 7, 8)

    query = (
        db.session.query(
            Empleado.id,
            Empleado.nombre,
            Empleado.apellido,
            Empleado.dni,
            Empleado.campana,
            func.sum(Asistencia.minutos_retraso).label("minutos_acumulados"),
            func.count(Asistencia.id).label("tardanzas_count")
        )
        .join(Asistencia)
        .filter(Asistencia.fecha.between(fi, ff))
    )
    if area:
        query = query.filter(Empleado.campana == area)

    query = query.filter(Asistencia.estado == "tardanza")

    filas = (
        query.group_by(Empleado.id)
        .order_by(db.desc("tardanzas_count"), db.desc("minutos_acumulados"))
        .limit(5)
        .all()
    )

    data = []
    for f in filas:
        avatar = "".join([part[0].upper() for part in f.nombre.split() + f.apellido.split() if part][:2])
        data.append({
            "id": f.id,
            "nombre": f.nombre,
            "apellido": f.apellido,
            "nombre_completo": f"{f.apellido}, {f.nombre}",
            "area": f.campana,
            "minutos_acumulados": int(f.minutos_acumulados or 0),
            "descuento_proyectado": float(f.tardanzas_count * 5.00),
            "avatar": avatar
        })

    return jsonify(data)


@dashboard_bp.route("/api/dashboard/campanas")
@login_required
def api_campanas():
    """Lista de Ã¡reas Ãºnicas para los filtros del frontend."""
    campanas = db.session.query(Empleado.campana).distinct().order_by(Empleado.campana).all()
    return jsonify([c[0] for c in campanas])


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Helpers privados de cÃ¡lculo de rango
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def _calcular_kpis_rango(fi: date, ff: date, area: str) -> dict:
    query = db.session.query(Asistencia.estado, func.count(Asistencia.id)).filter(Asistencia.fecha.between(fi, ff))
    if area:
        query = query.join(Empleado).filter(Empleado.campana == area)
    
    base = query.group_by(Asistencia.estado).all()
    mapa = {estado: total for estado, total in base}
    total = sum(mapa.values())

    presentes = mapa.get("presente", 0)
    tardanzas = mapa.get("tardanza", 0)
    faltas    = mapa.get("falta", 0)

    # Tasa de Puntualidad % (Presentes con respecto al total registrado)
    pct_puntualidad = round(presentes / total * 100, 1) if total else 100.0

    # Total Descuentos por Aplicar: Conteo de tardanzas multiplicado por S/. 5.00
    total_descuentos = float(tardanzas * 5.00)

    # Minutos de Tardanza Acumulados
    minutos_query = db.session.query(func.coalesce(func.sum(Asistencia.minutos_retraso), 0)).filter(Asistencia.fecha.between(fi, ff))
    if area:
        minutos_query = minutos_query.join(Empleado).filter(Empleado.campana == area)
    
    val_minutos = minutos_query.scalar()
    minutos_total = int(val_minutos) if val_minutos is not None else 0

    # Ãndice de Ausentismo Semanal (Faltas con respecto al total registrado)
    pct_ausentismo = round(faltas / total * 100, 1) if total else 0.0

    return {
        "presentes":        presentes,
        "tardanzas":        tardanzas,
        "faltas":           faltas,
        "justificados":     mapa.get("justificado", 0),
        "total":            total,
        "pct_puntualidad":  pct_puntualidad,
        "tasa_puntualidad": pct_puntualidad, # Llave duplicada para compatibilidad frontend
        "total_descuentos": total_descuentos,
        "minutos_tardanza": minutos_total,
        "pct_ausentismo":   pct_ausentismo,
        "ausentismo":       pct_ausentismo    # Llave duplicada para compatibilidad frontend
    }

