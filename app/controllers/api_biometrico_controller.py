"""
app/controllers/api_biometrico_controller.py — Endpoint centralizado de marcación biométrica

DISEÑO (Tesis):
  - Endpoint POST /api/marcar que recibe marcaciones desde terminales ZKTeco
    u otros dispositivos que soporten verificación por Huella o Facial.
  - Independiente de la marca del hardware: solo requiere dni, timestamp y tipo_verificacion.
  - Registra métricas de rendimiento (tiempo de respuesta, replicación cloud).

FLUJO:
  1. Recibe POST con {dni, timestamp, tipo_verificacion}
  2. Busca al empleado por DNI (o biometrico_id)
  3. Inserta la marcación en MySQL (primario GARANTIZADO)
  4. Sincroniza con Supabase (best-effort, no bloquea)
  5. Registra métricas del servidor (TPR, PRC)
  6. Procesa asistencia en vivo
  7. Retorna JSON con confirmación
"""
import time
import logging
from datetime import datetime, date, timezone

from flask import Blueprint, request, jsonify

from app import db
from app.models.empleado   import Empleado
from app.models.marcacion  import Marcacion
from app.services.SupabaseService  import SupabaseService
from app.services import metricas_service
from app.services import procesamiento_service

log = logging.getLogger(__name__)

api_bio_bp = Blueprint("api_biometrico", __name__)


@api_bio_bp.route("/api/marcar", methods=["POST"])
def marcar():
    """
    Endpoint centralizado de marcación biométrica híbrida.

    Parámetros POST (JSON):
        - dni (str):               DNI del empleado o id_empleado
        - timestamp (str):         Fecha y hora ISO-8601 (ej. 2026-07-15T08:05:30)
        - tipo_verificacion (str): 'Huella' o 'Facial'

    Opcionalmente acepta:
        - biometrico_id (int):     ID del dispositivo ZK (para compatibilidad)

    Respuesta exitosa (201):
        {
          "ok": true,
          "marcacion_id": 123,
          "empleado": "GARCIA, CARLOS",
          "tipo_verificacion": "Huella",
          "timestamp": "2026-07-15T08:05:30",
          "tiempo_respuesta_ms": 45.2,
          "replicado_supabase": true
        }

    Error (400/404/500):
        { "ok": false, "error": "mensaje" }
    """
    t_inicio = time.time()

    # ── 1. Parsear parámetros ─────────────────────────────────────
    data = request.get_json(silent=True) or {}

    dni                = str(data.get("dni", "")).strip()
    timestamp_str      = str(data.get("timestamp", "")).strip()
    tipo_verificacion  = str(data.get("tipo_verificacion", "")).strip()
    biometrico_id_raw  = data.get("biometrico_id")

    # Validaciones
    if not dni:
        return jsonify({"ok": False, "error": "El campo 'dni' es obligatorio."}), 400

    if not timestamp_str:
        return jsonify({"ok": False, "error": "El campo 'timestamp' es obligatorio."}), 400

    if tipo_verificacion not in ("Huella", "Facial"):
        return jsonify({
            "ok": False,
            "error": f"tipo_verificacion debe ser 'Huella' o 'Facial'. Recibido: '{tipo_verificacion}'"
        }), 400

    # Parsear timestamp
    try:
        ts = datetime.fromisoformat(timestamp_str)
    except ValueError:
        return jsonify({
            "ok": False,
            "error": f"Formato de timestamp inválido: '{timestamp_str}'. Use ISO-8601 (ej. 2026-07-15T08:05:30)"
        }), 400

    # ── 2. Buscar empleado ────────────────────────────────────────
    empleado = Empleado.query.filter_by(dni=dni, activo=True).first()

    # Fallback: buscar por biometrico_id si se proporcionó
    if empleado is None and biometrico_id_raw is not None:
        try:
            bio_id = int(biometrico_id_raw)
            empleado = Empleado.query.filter_by(biometrico_id=bio_id, activo=True).first()
        except (ValueError, TypeError):
            pass

    if empleado is None:
        return jsonify({
            "ok": False,
            "error": f"No se encontró empleado activo con DNI '{dni}'."
        }), 404

    # ── 3. Determinar tipo de marcación (entrada/salida) ──────────
    # Heurística: si ya tiene marcación de entrada hoy, la siguiente es salida
    hoy = ts.date()
    inicio_dia = datetime.combine(hoy, datetime.min.time())
    fin_dia    = datetime.combine(hoy, datetime.max.time())

    marcaciones_hoy = (
        Marcacion.query
        .filter(
            Marcacion.empleado_id == empleado.id,
            Marcacion.timestamp_marcacion.between(inicio_dia, fin_dia),
        )
        .order_by(Marcacion.timestamp_marcacion.asc())
        .all()
    )

    # Si no tiene marcaciones hoy → entrada; si tiene número par → entrada; impar → salida
    tipo_marca = "entrada" if len(marcaciones_hoy) % 2 == 0 else "salida"

    # ── 4. Verificar duplicado exacto ─────────────────────────────
    duplicado = Marcacion.query.filter_by(
        empleado_id=empleado.id,
        timestamp_marcacion=ts,
    ).first()

    if duplicado:
        return jsonify({
            "ok": False,
            "error": f"Ya existe una marcación idéntica (id={duplicado.id}) para este empleado en {timestamp_str}."
        }), 409

    # ── 5. Insertar marcación en MySQL (GARANTIZADO) ──────────────
    marcacion = Marcacion(
        empleado_id=empleado.id,
        timestamp_marcacion=ts,
        tipo=tipo_marca,
        fuente="biometrico",
        biometrico_id=empleado.biometrico_id,
        tipo_verificacion=tipo_verificacion,   # 'Huella' o 'Facial'
    )
    db.session.add(marcacion)
    db.session.commit()

    log.info(
        f"[API /api/marcar] Marcación registrada: "
        f"emp={empleado.nombre_completo} dni={dni} tipo={tipo_marca} "
        f"verificacion={tipo_verificacion} ts={ts}"
    )

    # ── 6. Sincronizar con Supabase (BEST-EFFORT) ────────────────
    replicado = False
    try:
        payload_supa = {
            "EmpleadoId":       empleado.id,
            "BiometricoId":     empleado.biometrico_id,
            "FechaHora":        ts.isoformat(),
            "TipoEvento":       tipo_marca,
            "TipoVerificacion": tipo_verificacion,
            "DNI":              empleado.dni,
        }
        resultado_supa = SupabaseService().SincronizarAsistencia(payload_supa)
        replicado = resultado_supa.get("ok", False)
    except Exception as e:
        log.warning(f"[API /api/marcar] Supabase best-effort falló: {e}")

    # ── 7. Registrar métricas del servidor ────────────────────────
    t_fin = time.time()
    tiempo_respuesta_ms = round((t_fin - t_inicio) * 1000, 2)

    try:
        metricas_service.RegistrarMetricaMarcacion(
            fecha=hoy,
            tiempo_respuesta_ms=tiempo_respuesta_ms,
            replicado_supabase=replicado,
        )
    except Exception as e:
        log.warning(f"[API /api/marcar] Error registrando métricas: {e}")

    # ── 8. Procesar asistencia en vivo ────────────────────────────
    try:
        procesamiento_service.ProcesarMarcacionEnVivo(empleado.biometrico_id or empleado.id, ts)
    except Exception as e:
        log.warning(f"[API /api/marcar] Error procesando asistencia en vivo: {e}")

    # ── 9. Respuesta exitosa ──────────────────────────────────────
    return jsonify({
        "ok":                  True,
        "marcacion_id":        marcacion.id,
        "empleado":            empleado.nombre_completo,
        "empleado_id":         empleado.id,
        "dni":                 empleado.dni,
        "tipo_marca":          tipo_marca,
        "tipo_verificacion":   tipo_verificacion,
        "timestamp":           ts.isoformat(),
        "tiempo_respuesta_ms": tiempo_respuesta_ms,
        "replicado_supabase":  replicado,
    }), 201


@api_bio_bp.route("/api/marcar", methods=["GET"])
def marcar_info():
    """
    Documentación del endpoint para desarrollo/testing.
    """
    return jsonify({
        "endpoint": "/api/marcar",
        "metodo":   "POST",
        "descripcion": "Endpoint centralizado de marcación biométrica híbrida (ZKTeco / otros)",
        "parametros": {
            "dni":               "(str, obligatorio) DNI del empleado",
            "timestamp":         "(str, obligatorio) Fecha y hora ISO-8601",
            "tipo_verificacion": "(str, obligatorio) 'Huella' o 'Facial'",
            "biometrico_id":     "(int, opcional) ID en el dispositivo ZK",
        },
        "ejemplo": {
            "dni": "72345678",
            "timestamp": "2026-07-15T08:05:30",
            "tipo_verificacion": "Huella",
        },
    })
