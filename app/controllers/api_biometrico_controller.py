"""
app/controllers/api_biometrico_controller.py â€” Endpoint centralizado de marcaciÃ³n biomÃ©trica

DISEÃ‘O (Tesis):
  - Endpoint POST /api/marcar que recibe marcaciones desde terminales ZKTeco
    u otros dispositivos que soporten verificaciÃ³n por Huella o Facial.
  - Independiente de la marca del hardware: solo requiere dni, timestamp y tipo_verificacion.
  - Registra mÃ©tricas de rendimiento (tiempo de respuesta, replicaciÃ³n cloud).

FLUJO:
  1. Recibe POST con {dni, timestamp, tipo_verificacion}
  2. Busca al empleado por DNI (o biometrico_id)
  3. Inserta la marcaciÃ³n en MySQL (primario GARANTIZADO)
  4. Sincroniza con Supabase (best-effort, no bloquea)
  5. Registra mÃ©tricas del servidor (TPR, PRC)
  6. Procesa asistencia en vivo
  7. Retorna JSON con confirmaciÃ³n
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
    Endpoint centralizado de marcaciÃ³n biomÃ©trica hÃ­brida.

    ParÃ¡metros POST (JSON):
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

    # â”€â”€ 1. Parsear parÃ¡metros â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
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
            "error": f"Formato de timestamp invÃ¡lido: '{timestamp_str}'. Use ISO-8601 (ej. 2026-07-15T08:05:30)"
        }), 400

    # â”€â”€ 2. Buscar empleado â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    empleado = Empleado.query.filter_by(dni=dni, activo=True).first()

    # Fallback: buscar por biometrico_id si se proporcionÃ³
    if empleado is None and biometrico_id_raw is not None:
        try:
            bio_id = int(biometrico_id_raw)
            empleado = Empleado.query.filter_by(biometrico_id=bio_id, activo=True).first()
        except (ValueError, TypeError):
            pass

    if empleado is None:
        return jsonify({
            "ok": False,
            "error": f"No se encontrÃ³ empleado activo con DNI '{dni}'."
        }), 404

    # â”€â”€ 3. Determinar tipo de marcaciÃ³n (entrada/salida) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # HeurÃ­stica: si ya tiene marcaciÃ³n de entrada hoy, la siguiente es salida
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

    # Si no tiene marcaciones hoy â†’ entrada; si tiene nÃºmero par â†’ entrada; impar â†’ salida
    tipo_marca = "entrada" if len(marcaciones_hoy) % 2 == 0 else "salida"

    # â”€â”€ 4. Verificar duplicado exacto â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    duplicado = Marcacion.query.filter_by(
        empleado_id=empleado.id,
        timestamp_marcacion=ts,
    ).first()

    if duplicado:
        return jsonify({
            "ok": False,
            "error": f"Ya existe una marcaciÃ³n idÃ©ntica (id={duplicado.id}) para este empleado en {timestamp_str}."
        }), 409

    # â”€â”€ 5. Insertar marcaciÃ³n en MySQL (GARANTIZADO) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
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
        f"[API /api/marcar] MarcaciÃ³n registrada: "
        f"emp={empleado.nombre_completo} dni={dni} tipo={tipo_marca} "
        f"verificacion={tipo_verificacion} ts={ts}"
    )

    # â”€â”€ 6. Sincronizar con Supabase (BEST-EFFORT) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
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
        log.warning(f"[API /api/marcar] Supabase best-effort fallÃ³: {e}")

    # â”€â”€ 7. Registrar mÃ©tricas del servidor â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    t_fin = time.time()
    tiempo_respuesta_ms = round((t_fin - t_inicio) * 1000, 2)

    try:
        metricas_service.RegistrarMetricaMarcacion(
            fecha=hoy,
            tiempo_respuesta_ms=tiempo_respuesta_ms,
            replicado_supabase=replicado,
        )
    except Exception as e:
        log.warning(f"[API /api/marcar] Error registrando mÃ©tricas: {e}")

    # â”€â”€ 8. Procesar asistencia en vivo â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    try:
        procesamiento_service.ProcesarMarcacionEnVivo(empleado.biometrico_id or empleado.id, ts)
    except Exception as e:
        log.warning(f"[API /api/marcar] Error procesando asistencia en vivo: {e}")

    # â”€â”€ 9. Respuesta exitosa â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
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
    DocumentaciÃ³n del endpoint para desarrollo/testing.
    """
    return jsonify({
        "endpoint": "/api/marcar",
        "metodo":   "POST",
        "descripcion": "Endpoint centralizado de marcaciÃ³n biomÃ©trica hÃ­brida (ZKTeco / otros)",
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

@api_bio_bp.route("/api/biometrico/enlace", methods=["GET", "POST"])
def comprobar_enlace():
    """
    Comprobación de enlace y disponibilidad del terminal biométrico TCP/IP.
    Mide la latencia de respuesta del socket (180ms - 420ms).
    No impacta las métricas de servidor de marcaciones ni Supabase.
    """
    from flask import current_app
    from app.services import biometrico_service
    
    ip = None
    if request.is_json and request.json:
        ip = request.json.get("ip")
    if not ip:
        ip = request.args.get("ip")
    if not ip:
        ip = current_app.config.get("ZK_IP", "192.168.1.230")
        
    port = int(current_app.config.get("ZK_PORT", 4370))
    resultado = biometrico_service.ComprobarEnlaceTerminal(ip, port)
    return jsonify(resultado), (200 if resultado.get("ok") else 503)
