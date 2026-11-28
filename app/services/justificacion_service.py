"""
app/services/justificacion_service.py
Manejo de archivos PDF de justificación de faltas/tardanzas

REFACTORIZADO: Funciones renombradas a CamelCase (v2.0)
"""
import os
import uuid
import logging
from datetime import datetime, timezone
from werkzeug.utils import secure_filename
from flask import current_app

from app import db
from app.models.asistencia    import Asistencia
from app.models.justificacion import Justificacion
from app.services             import audit_service

log = logging.getLogger(__name__)

ALLOWED_MIME = {"application/pdf", "image/jpeg", "image/png"}


def GuardarJustificacion(
    asistencia_id: int,
    tipo: str,
    descripcion: str,
    archivo,           # werkzeug FileStorage
    usuario_id: int,
) -> tuple:
    """
    Guarda el archivo PDF en disco y actualiza la asistencia como 'justificado'.

    Returns:
        (justificacion, error_msg)
    """
    asistencia = db.session.get(Asistencia, asistencia_id)
    if asistencia is None:
        return None, "Asistencia no encontrada."

    # Validar archivo
    if archivo and archivo.filename:
        nombre_seguro = secure_filename(archivo.filename)
        ext = os.path.splitext(nombre_seguro)[1].lower()
        if ext not in (".pdf", ".jpg", ".jpeg", ".png"):
            return None, "Solo se permiten archivos PDF, JPG o PNG."

        # Nombre único para evitar colisiones
        uuid_str   = uuid.uuid4().hex[:8]
        timestamp  = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        nombre_guardado = f"just_{asistencia_id}_{timestamp}_{uuid_str}{ext}"

        upload_folder = current_app.config["UPLOAD_FOLDER"]
        os.makedirs(upload_folder, exist_ok=True)
        ruta_completa = os.path.join(upload_folder, nombre_guardado)
        archivo.save(ruta_completa)
    else:
        nombre_seguro   = None
        nombre_guardado = None

    # Crear o actualizar justificación
    just = Justificacion.query.filter_by(asistencia_id=asistencia_id).first()
    if just is None:
        just = Justificacion(asistencia_id=asistencia_id, empleado_id=asistencia.empleado_id)
        db.session.add(just)

    estado_anterior = asistencia.to_dict()

    just.tipo          = tipo
    just.descripcion   = descripcion
    just.archivo_nombre = nombre_seguro
    just.archivo_path   = nombre_guardado
    just.subido_por_id  = usuario_id

    # Cambiar estado de asistencia a "justificado"
    asistencia.estado = "justificado"

    db.session.commit()

    # Auditoría
    emp = asistencia.empleado
    audit_service.Log(
        accion="NUEVA_JUSTIFICACION",
        descripcion=(
            f"Usuario (id={usuario_id}) cargó justificación '{nombre_seguro or 'sin archivo'}' "
            f"para empleado {emp.nombre_completo if emp else asistencia.empleado_id} "
            f"— fecha {asistencia.fecha} — tipo: {tipo}"
        ),
        valor_anterior=estado_anterior,
        valor_nuevo=asistencia.to_dict(),
        entidad="asistencias",
        entidad_id=asistencia_id,
    )

    return just, None


# Alias para evitar error de tipo hint en versiones antiguas de Python
Tuple_like = tuple
