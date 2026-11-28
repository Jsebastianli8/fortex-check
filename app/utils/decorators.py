"""
app/utils/decorators.py — Decoradores RBAC para control de acceso por roles

Roles del sistema:
  - admin_ti:   Acceso total (incluye panel técnico / soporte)
  - rrhh:       Acceso a gestión de asistencias, métricas de negocio
  - supervisor: Acceso de lectura a su propia área
"""
from functools import wraps
from flask import abort
from flask_login import current_user


def role_required(*roles):
    """
    Decorador que restringe el acceso a uno o más roles.

    Uso:
        @role_required("admin_ti", "rrhh")
        def vista_rrhh():
            ...

    Si el usuario no tiene ninguno de los roles permitidos, retorna 403.
    """
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                abort(401)
            if current_user.rol not in roles:
                abort(403)
            return f(*args, **kwargs)
        return wrapper
    return decorator
