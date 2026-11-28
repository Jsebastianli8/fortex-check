"""
app/controllers/log_controller.py — Vista de auditoría para Admin TI
"""
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user

from app import db
from app.models.log_sistema import LogSistema
from app.models.usuario     import Usuario

log_bp = Blueprint("logs", __name__, url_prefix="/logs")


@log_bp.route("/")
@login_required
def lista():
    if not current_user.es_admin():
        from flask import abort
        abort(403)

    accion   = request.args.get("accion",   "")
    usuario  = request.args.get("usuario",  "")
    fecha_i  = request.args.get("fecha_inicio", "")
    fecha_f  = request.args.get("fecha_fin",    "")
    page     = int(request.args.get("page", 1))

    query = LogSistema.query

    if accion:
        query = query.filter(LogSistema.accion == accion)
    if usuario:
        u = Usuario.query.filter_by(username=usuario).first()
        if u:
            query = query.filter(LogSistema.usuario_id == u.id)
    if fecha_i:
        from datetime import datetime
        try:
            query = query.filter(LogSistema.timestamp >= datetime.fromisoformat(fecha_i))
        except ValueError:
            pass
    if fecha_f:
        from datetime import datetime
        try:
            query = query.filter(LogSistema.timestamp <= datetime.fromisoformat(fecha_f + "T23:59:59"))
        except ValueError:
            pass

    paginacion = query.order_by(LogSistema.timestamp.desc()).paginate(
        page=page, per_page=100, error_out=False
    )

    acciones_disponibles = [
        "LOGIN", "LOGOUT", "MODIFICACION", "CARGA_ARCHIVO",
        "NUEVA_JUSTIFICACION", "ELIMINAR", "CREAR",
    ]
    usuarios = Usuario.query.order_by(Usuario.username).all()

    return render_template(
        "logs/lista.html",
        logs=paginacion.items,
        paginacion=paginacion,
        acciones=acciones_disponibles,
        usuarios=usuarios,
        filtros={
            "accion":        accion,
            "usuario":       usuario,
            "fecha_inicio":  fecha_i,
            "fecha_fin":     fecha_f,
        },
    )


@log_bp.route("/api/<int:log_id>")
@login_required
def api_detalle(log_id: int):
    """Devuelve el JSON completo de un log para el modal de detalle."""
    if not current_user.es_admin():
        return jsonify({"error": "Acceso denegado"}), 403
    entrada = db.get_or_404(LogSistema, log_id)
    return jsonify(entrada.to_dict())
