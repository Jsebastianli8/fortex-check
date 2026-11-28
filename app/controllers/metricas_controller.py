"""
app/controllers/metricas_controller.py — API endpoints para indicadores operativos

Expone los indicadores operativos del sistema para el Dashboard de administración:
  - /api/metricas/tesis       → Snapshot consolidado de indicadores operativos (DS, TPR, II, TA, PRC, TCA)
  - /api/metricas/servidor    → Métricas del servidor (DS, TPR, PRC)
  - /api/metricas/negocio     → Indicadores de negocio (II, TA)
  - /api/metricas/replicacion → Detalle de replicación cloud (PRC)
  - /api/metricas/planilla    → Registrar/consultar tiempo de consolidación de asistencia
"""
from datetime import date
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user

from app.services import metricas_service

metricas_bp = Blueprint("metricas", __name__)


@metricas_bp.route("/indicadores")
@login_required
def vista_indicadores():
    """Renderiza la vista HTML del Dashboard de Indicadores Operativos."""
    if not current_user.es_admin():
        from flask import abort
        abort(403)
    return render_template("metricas/indicadores.html")


def _parsear_rango(req) -> tuple:
    """Parsea fecha_inicio y fecha_fin de los query params, con fechas por defecto 2026-09-23 y 2026-11-28."""
    desde = req.args.get("desde", "")
    hasta = req.args.get("hasta", "")
    area  = req.args.get("area", "")

    try:
        fi = date.fromisoformat(desde) if desde else date(2026, 9, 23)
        ff = date.fromisoformat(hasta) if hasta else date(2026, 11, 28)
    except ValueError:
        fi = date(2026, 9, 23)
        ff = date(2026, 11, 28)

    return fi, ff, area


@metricas_bp.route("/api/metricas/tesis")
@login_required
def api_snapshot_tesis():
    """
    Snapshot consolidado de los indicadores operativos del sistema.
    Combina indicadores de servicio + servidor en un solo JSON.
    Query params: desde, hasta, area (opcionales)
    """
    fi, ff, area = _parsear_rango(request)
    snapshot = metricas_service.ObtenerSnapshotTesis(fi, ff, area)
    snapshot["rango"] = {"desde": fi.isoformat(), "hasta": ff.isoformat()}
    return jsonify(snapshot)


@metricas_bp.route("/api/metricas/servidor")
@login_required
def api_metricas_servidor():
    """
    Métricas del servidor: DS, TPR, PRC con detalle diario.
    """
    fi, ff, _ = _parsear_rango(request)
    servidor = metricas_service.ObtenerMetricasServidor(fi, ff)
    return jsonify(servidor)


@metricas_bp.route("/api/metricas/negocio")
@login_required
def api_metricas_negocio():
    """
    Indicadores de negocio: II, TA con datos de soporte.
    """
    fi, ff, area = _parsear_rango(request)
    negocio = metricas_service.CalcularIndicadoresNegocio(fi, ff, area)
    return jsonify(negocio)


@metricas_bp.route("/api/metricas/replicacion")
@login_required
def api_replicacion():
    """
    Detalle de replicación cloud (PRC) con desglose diario.
    """
    fi, ff, _ = _parsear_rango(request)
    servidor = metricas_service.ObtenerMetricasServidor(fi, ff)
    return jsonify({
        "porcentaje_replicacion_cloud": servidor["porcentaje_replicacion_cloud"],
        "dias_con_metricas":            servidor["dias_con_metricas"],
        "detalle_diario":               servidor["detalle_diario"],
    })


@metricas_bp.route("/api/metricas/planilla", methods=["GET", "POST"])
@login_required
def api_planilla():
    """
    GET:  Consulta las horas de consolidación de asistencia en el rango.
    POST: Registra las horas invertidas por RRHH para una fecha.
          Body JSON: { "fecha": "2026-11-28", "horas": 1.5 }
    """
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        fecha_str = data.get("fecha", "")
        horas     = data.get("horas", 0)

        try:
            fecha = date.fromisoformat(fecha_str)
        except ValueError:
            return jsonify({"ok": False, "error": "Fecha inválida."}), 400

        try:
            horas = float(horas)
        except (ValueError, TypeError):
            return jsonify({"ok": False, "error": "El campo 'horas' debe ser numérico."}), 400

        metricas_service.RegistrarTiempoPlanilla(fecha, horas)
        return jsonify({"ok": True, "fecha": fecha.isoformat(), "horas": horas})

    # GET
    fi, ff, _ = _parsear_rango(request)
    servidor = metricas_service.ObtenerMetricasServidor(fi, ff)
    return jsonify({
        "horas_procesamiento_rrhh": servidor["horas_procesamiento_rrhh"],
        "dias_con_metricas":        servidor["dias_con_metricas"],
    })
