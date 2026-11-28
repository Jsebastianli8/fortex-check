"""
app/controllers/archivo_controller.py
Carga de archivos CSV/TXT del biométrico + inicio de procesamiento

REFACTORIZADO (v2.0):
  - Llamadas a servicios actualizadas a CamelCase
  - Integración de persistencia dual: MySQL (primario) + Supabase (best-effort)
  - v2.1: Importación masiva de personal desde Excel (.xlsx)
"""
import io
import os
from datetime import date
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, jsonify
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from app import db
from app.models.empleado import Empleado
from app.services import biometrico_service, procesamiento_service, audit_service
from app.services.SupabaseService import SupabaseService

archivo_bp = Blueprint("archivos", __name__, url_prefix="/archivos")

EXTENSIONES_CSV = {"csv", "txt"}


def _extension_permitida(nombre: str, permitidas: set) -> bool:
    return "." in nombre and nombre.rsplit(".", 1)[1].lower() in permitidas


@archivo_bp.route("/cargar", methods=["GET", "POST"])
@login_required
def cargar():
    if not current_user.puede_editar():
        flash("No tienes permisos para cargar archivos.", "danger")
        return redirect(url_for("dashboard.index"))

    resultado = None

    if request.method == "POST":
        accion = request.form.get("accion", "csv")

        # ── Opción 1: Carga de CSV ───────────────────────────────────────
        if accion == "csv":
            archivo = request.files.get("archivo_csv")
            if not archivo or archivo.filename == "":
                flash("No se seleccionó ningún archivo.", "warning")
                return redirect(request.url)

            if not _extension_permitida(archivo.filename, EXTENSIONES_CSV):
                flash("Solo se permiten archivos .csv o .txt", "danger")
                return redirect(request.url)

            contenido = archivo.read()

            # Paso 1: Parsear CSV → lista de registros
            registros, errores = biometrico_service.ParsearCsv(contenido)

            if not registros:
                flash(f"El archivo no contiene datos válidos. Errores: {len(errores)}", "danger")
                return redirect(request.url)

            # ── PERSISTENCIA PRIMARIA: MySQL/XAMPP (GARANTIZADO) ──────────
            insertados, omitidos, err_imp = procesamiento_service.ImportarMarcacionesDesdeLista(registros)

            # ── PERSISTENCIA SECUNDARIA: Supabase (BEST-EFFORT) ──────────
            # Si no hay internet o Supabase falla, el guardado en MySQL ya está completo.
            supabase_resultado = SupabaseService().SincronizarLote(registros)
            if not supabase_resultado.get("ok"):
                # Solo se registra en log; el usuario NO recibe error por esto
                pass  # El warning ya fue logueado dentro de SupabaseService

            # Procesar asistencias si se indica
            if request.form.get("procesar_ahora") == "on":
                fecha_inicio = date.fromisoformat(request.form.get("fecha_inicio", date.today().isoformat()))
                fecha_fin    = date.fromisoformat(request.form.get("fecha_fin",    date.today().isoformat()))
                contadores   = procesamiento_service.ProcesarRango(fecha_inicio, fecha_fin)
            else:
                contadores = None

            audit_service.LogCargaArchivo(
                nombre_archivo=secure_filename(archivo.filename),
                registros_procesados=insertados,
            )

            resultado = {
                "tipo":        "csv",
                "insertados":  insertados,
                "omitidos":    omitidos,
                "errores_csv": errores[:20],
                "errores_imp": err_imp[:20],
                "contadores":  contadores,
            }
            flash(f"Archivo procesado: {insertados} marcaciones nuevas, {omitidos} duplicadas.", "success")



    return render_template("archivos/cargar.html", resultado=resultado)


# ── Endpoint JSON para Polling (Live Tracking) ─────────────────────────────
@archivo_bp.route("/api/asistencias/recientes", methods=["GET"])
@login_required
def asistencias_recientes():
    """
    Endpoint ultra-ligero para el frontend reactivo.
    Devuelve las últimas marcaciones registradas directamente desde la tabla de logs crudos ('marcaciones').
    """
    from flask import jsonify
    from sqlalchemy import text
    
    query = text("""
        SELECT 
            marcaciones.id,
            COALESCE(CONCAT(empleados.nombre, ' ', empleados.apellido), 'Usuario No Registrado') AS nombre_completo,
            empleados.campana,
            empleados.cargo,
            marcaciones.timestamp_marcacion,
            marcaciones.tipo,
            marcaciones.biometrico_id
        FROM marcaciones
        LEFT JOIN empleados 
            ON CAST(marcaciones.biometrico_id AS UNSIGNED) = CAST(empleados.biometrico_id AS UNSIGNED)
        ORDER BY marcaciones.id DESC
        LIMIT 10
    """)
    
    result = db.session.execute(query).fetchall()
    
    data = []
    for row in result:
        data.append({
            "id": row.id,
            "empleado_nombre": row.nombre_completo,
            "campana": row.campana or "",
            "cargo": row.cargo or "",
            "hora_marca": row.timestamp_marcacion.strftime("%H:%M:%S") if row.timestamp_marcacion else "",
            "tipo_marca": row.tipo,
            "fuente": "biometrico",
            "biometrico_id": row.biometrico_id
        })
        
    return jsonify({"ok": True, "data": data}), 200


# ════════════════════════════════════════════════════════════════════════════
# IMPORTACIÓN MASIVA DE PERSONAL DESDE EXCEL (.xlsx)
# Consumido por ImportPersonalUI en fortex.js mediante Fetch + FormData.
# ════════════════════════════════════════════════════════════════════════════

# Columnas que el Excel DEBE contener (exactas, sin importar mayúsculas/minúsculas)
_COLS_REQUERIDAS = {"APELLIDO", "NOMBRE", "DNI", "ID BIOMÉTRICO", "CAMPAÑA"}

# Alias alternativos aceptados para tolerancia de tipeo
_ALIAS_COLS = {
    "BIOMETRICO":    "ID BIOMÉTRICO",
    "ID BIOMETRICO": "ID BIOMÉTRICO",
    "CAMPANA":       "CAMPAÑA",
    "CAMPAÑA/ÁREA":  "CAMPAÑA",
    "CAMPAÑA / ÁREA": "CAMPAÑA",
    "AREA":          "CAMPAÑA",
    "ÁREA":          "CAMPAÑA",
}


def _normalizar_columnas(df):
    """
    Normaliza los nombres de columna del DataFrame:
      · Elimina espacios extra y convierte a mayúsculas.
      · Aplica alias para columnas con variantes de nombre aceptadas.
    Retorna el DataFrame con columnas renombradas.
    """
    import pandas as pd

    mapa = {}
    for col in df.columns:
        normalizado = col.strip().upper()
        # Aplicar alias si existe
        mapa[col] = _ALIAS_COLS.get(normalizado, normalizado)
    return df.rename(columns=mapa)


@archivo_bp.route("/importar-excel-personal", methods=["POST"])
@login_required
def importar_excel_personal():
    """
    Importa masivamente empleados desde un archivo Excel (.xlsx / .xls).

    FORMATO DEL EXCEL (columnas obligatorias):
        APELLIDO | NOMBRE | DNI | ID BIOMÉTRICO | CAMPAÑA
    Columna opcional:
        CARGO

    LÓGICA DE PERSISTENCIA (UPSERT por DNI):
        · Si el DNI NO existe → inserta el empleado como nuevo (activo=True).
        · Si el DNI YA existe → actualiza nombre, apellido, campaña, cargo
          y biometrico_id. NO desactiva ni borra registros existentes.

    RESPUESTAS JSON:
        200 { "ok": true,  "registrados": N, "actualizados": M,
                           "errores_fila": [...] }
        400 { "ok": false, "error": "...", "columnas_faltantes": [...] }
        403 { "ok": false, "error": "Sin permisos" }
    """
    # ── Permisos ──────────────────────────────────────────────────────────
    if not current_user.puede_editar():
        return jsonify({"ok": False, "error": "Sin permisos para realizar esta acción."}), 403

    # ── Validar que se envió un archivo ───────────────────────────────────
    archivo = request.files.get("archivo_excel")
    if not archivo or archivo.filename == "":
        return jsonify({"ok": False, "error": "No se recibió ningún archivo Excel."}), 400

    nombre = secure_filename(archivo.filename).lower()
    if not (nombre.endswith(".xlsx") or nombre.endswith(".xls")):
        return jsonify({
            "ok":    False,
            "error": "Solo se aceptan archivos .xlsx o .xls. "
                     f"Se recibió: {archivo.filename!r}",
        }), 400

    # ── Leer Excel en memoria (sin escribir al disco) ─────────────────────
    try:
        import pandas as pd
        contenido = archivo.read()
        df = pd.read_excel(io.BytesIO(contenido), dtype=str)  # dtype=str → preserva ceros iniciales
    except Exception as exc:
        return jsonify({
            "ok":    False,
            "error": f"No se pudo leer el archivo Excel: {exc}",
        }), 400

    if df.empty:
        return jsonify({"ok": False, "error": "El archivo Excel está vacío."}), 400

    # ── Normalizar nombres de columna ─────────────────────────────────────
    df = _normalizar_columnas(df)

    # ── Validar columnas requeridas ───────────────────────────────────────
    cols_presentes    = set(df.columns.str.strip().str.upper())
    cols_faltantes    = sorted(_COLS_REQUERIDAS - cols_presentes)
    if cols_faltantes:
        return jsonify({
            "ok":                False,
            "error":             "El archivo no contiene todas las columnas requeridas.",
            "columnas_faltantes": cols_faltantes,
            "columnas_detectadas": sorted(cols_presentes),
        }), 400

    # ── Limpiar y tipar cada columna ──────────────────────────────────────
    def _limpiar(serie):
        """Quita espacios, reemplaza NaN por cadena vacía."""
        return serie.fillna("").astype(str).str.strip()

    df["APELLIDO"]      = _limpiar(df["APELLIDO"]).str.upper()
    df["NOMBRE"]        = _limpiar(df["NOMBRE"]).str.upper()
    df["DNI"]           = _limpiar(df["DNI"])          # str → preserva ceros
    df["CAMPAÑA"]       = _limpiar(df["CAMPAÑA"])
    df["CARGO"]         = _limpiar(df["CARGO"]) if "CARGO" in df.columns else ""

    # ID BIOMÉTRICO: convertir a entero, marcar filas inválidas
    df["ID BIOMÉTRICO"] = _limpiar(df["ID BIOMÉTRICO"])

    # ── Procesar fila a fila (UPSERT) ─────────────────────────────────────
    registrados = 0
    actualizados = 0
    errores_fila = []          # filas que se saltaron por datos inválidos

    for idx, fila in df.iterrows():
        num_fila = idx + 2     # +2: encabezado (fila 1) + índice 0-based

        dni      = fila["DNI"]
        apellido = fila["APELLIDO"]
        nombre   = fila["NOMBRE"]
        campana  = fila["CAMPAÑA"]
        cargo    = fila.get("CARGO", "")
        bio_raw  = fila["ID BIOMÉTRICO"]

        # ── Validaciones mínimas por fila ─────────────────────────────────
        if not dni:
            errores_fila.append({"fila": num_fila, "error": "DNI vacío — fila omitida."})
            continue
        if not apellido or not nombre:
            errores_fila.append({"fila": num_fila, "dni": dni,
                                  "error": "APELLIDO o NOMBRE vacíos — fila omitida."})
            continue
        if not campana:
            errores_fila.append({"fila": num_fila, "dni": dni,
                                  "error": "CAMPAÑA vacía — fila omitida."})
            continue

        # Convertir biometrico_id a int
        try:
            bio_id = int(float(bio_raw)) if bio_raw else None
        except (ValueError, TypeError):
            errores_fila.append({"fila": num_fila, "dni": dni,
                                  "error": f"ID BIOMÉTRICO inválido ({bio_raw!r}) — se guardará como NULL."})
            bio_id = None

        # ── UPSERT: buscar por DNI ────────────────────────────────────────
        try:
            emp = Empleado.query.filter_by(dni=dni).first()

            if emp is None:
                # INSERT — nuevo empleado
                emp = Empleado(
                    dni=dni,
                    nombre=nombre,
                    apellido=apellido,
                    campana=campana,
                    cargo=cargo or None,
                    biometrico_id=bio_id,
                    activo=True,
                )
                db.session.add(emp)
                registrados += 1
            else:
                # UPDATE — actualizar datos manteniendo relaciones y fecha_ingreso
                emp.nombre        = nombre
                emp.apellido      = apellido
                emp.campana       = campana
                emp.biometrico_id = bio_id
                if cargo:          # solo sobreescribir cargo si viene en el Excel
                    emp.cargo = cargo
                actualizados += 1

        except Exception as exc_fila:
            db.session.rollback()
            errores_fila.append({"fila": num_fila, "dni": dni,
                                  "error": f"Error de base de datos: {exc_fila}"})
            continue

    # ── Commit único al final (batch) ─────────────────────────────────────
    try:
        db.session.commit()
    except Exception as exc_commit:
        db.session.rollback()
        return jsonify({
            "ok":    False,
            "error": f"Error al guardar en la base de datos: {exc_commit}",
        }), 500

    # ── Auditoría ─────────────────────────────────────────────────────────
    audit_service.Log(
        accion="IMPORTACION_EXCEL",
        descripcion=(
            f"Usuario {current_user.username} importó personal desde Excel: "
            f"{registrados} nuevos, {actualizados} actualizados, "
            f"{len(errores_fila)} filas con error."
        ),
        valor_nuevo={
            "archivo":     nombre,
            "registrados": registrados,
            "actualizados": actualizados,
            "errores":     len(errores_fila),
        },
        entidad="empleados",
    )

    return jsonify({
        "ok":          True,
        "registrados": registrados,
        "actualizados": actualizados,
        "errores_fila": errores_fila[:20],   # max 20 para no saturar la respuesta
    }), 200
