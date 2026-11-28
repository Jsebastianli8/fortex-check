"""
app/services/audit_service.py — Helper centralizado para escribir logs de auditoría
Uso: audit_service.Log(accion, descripcion, valor_anterior, valor_nuevo, entidad, entidad_id)

REFACTORIZADO: Funciones renombradas a CamelCase (v2.0)
"""
from flask import request
from flask_login import current_user
from datetime import datetime, timezone

from app import db
from app.models.log_sistema import LogSistema


def Log(
    accion: str,
    descripcion: str,
    valor_anterior: dict = None,
    valor_nuevo: dict = None,
    entidad: str = None,
    entidad_id: int = None,
) -> LogSistema:
    """
    Registra un evento de auditoría en logs_sistema.

    Args:
        accion: Tipo de acción (LOGIN, LOGOUT, MODIFICACION, CARGA_ARCHIVO, etc.)
        descripcion: Texto legible para humanos que describe el evento
        valor_anterior: Dict con el estado anterior del registro (para MODIFICACION)
        valor_nuevo: Dict con el estado nuevo del registro (para MODIFICACION)
        entidad: Nombre de la tabla afectada (ej. 'asistencias')
        entidad_id: ID del registro afectado

    Returns:
        LogSistema: El objeto de log creado y guardado
    """
    usuario_id = None
    if current_user and current_user.is_authenticated:
        usuario_id = current_user.id

    # Obtener IP del request (considera proxies)
    ip = None
    if request:
        ip = request.headers.get("X-Forwarded-For", request.remote_addr)
        if ip and "," in ip:
            ip = ip.split(",")[0].strip()

    entrada = LogSistema(
        usuario_id=usuario_id,
        accion=accion,
        descripcion=descripcion,
        valor_anterior=valor_anterior,
        valor_nuevo=valor_nuevo,
        ip_origen=ip,
        entidad=entidad,
        entidad_id=entidad_id,
        timestamp=datetime.now(timezone.utc),
    )

    db.session.add(entrada)
    db.session.commit()
    return entrada


def LogModificacionAsistencia(asistencia_antes: dict, asistencia_despues: dict, empleado_str: str) -> LogSistema:
    """Helper específico para modificaciones de asistencia con diff claro."""
    descripcion = (
        f"Usuario {getattr(current_user, 'username', 'desconocido')} modificó asistencia "
        f"del empleado {empleado_str} — "
        f"Estado: {asistencia_antes.get('estado')} → {asistencia_despues.get('estado')}"
    )
    return Log(
        accion="MODIFICACION",
        descripcion=descripcion,
        valor_anterior=asistencia_antes,
        valor_nuevo=asistencia_despues,
        entidad="asistencias",
        entidad_id=asistencia_despues.get("id"),
    )


def LogCargaArchivo(nombre_archivo: str, registros_procesados: int, empleado_str: str = "") -> LogSistema:
    """Helper para el log de carga de archivos CSV/TXT."""
    descripcion = (
        f"Usuario {getattr(current_user, 'username', 'desconocido')} cargó '{nombre_archivo}' — "
        f"{registros_procesados} marcaciones procesadas. {empleado_str}"
    )
    return Log(
        accion="CARGA_ARCHIVO",
        descripcion=descripcion,
        valor_nuevo={"archivo": nombre_archivo, "registros": registros_procesados},
        entidad="marcaciones",
    )
