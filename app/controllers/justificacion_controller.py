"""
app/controllers/justificacion_controller.py — Carga de PDFs de justificación
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, send_from_directory, current_app
from flask_login import login_required, current_user

from app import db
from app.models.asistencia    import Asistencia
from app.models.justificacion import Justificacion
from app.services             import justificacion_service

justificacion_bp = Blueprint("justificaciones", __name__, url_prefix="/justificaciones")

TIPOS = ["constancia_medica", "permiso", "vacaciones", "otro"]


@justificacion_bp.route("/nueva/<int:asistencia_id>", methods=["GET", "POST"])
@login_required
def nueva(asistencia_id: int):
    if not current_user.puede_editar():
        flash("Sin permisos.", "danger")
        return redirect(url_for("asistencias.lista"))

    asistencia = db.get_or_404(Asistencia, asistencia_id)

    if request.method == "POST":
        tipo        = request.form.get("tipo", "otro")
        descripcion = request.form.get("descripcion", "").strip()
        archivo     = request.files.get("archivo_pdf")

        just, error = justificacion_service.GuardarJustificacion(
            asistencia_id=asistencia_id,
            tipo=tipo,
            descripcion=descripcion,
            archivo=archivo,
            usuario_id=current_user.id,
        )

        if error:
            flash(f"Error: {error}", "danger")
        else:
            emp = asistencia.empleado
            flash(
                f"Justificación cargada para {emp.nombre_completo if emp else ''} "
                f"— {asistencia.fecha.strftime('%d/%m/%Y')}.",
                "success",
            )
            return redirect(url_for("asistencias.lista"))

    return render_template(
        "justificaciones/nueva.html",
        asistencia=asistencia,
        tipos=TIPOS,
    )


@justificacion_bp.route("/ver/<int:just_id>")
@login_required
def ver(just_id: int):
    just = db.get_or_404(Justificacion, just_id)
    if not just.archivo_path:
        flash("Esta justificación no tiene archivo adjunto.", "warning")
        return redirect(url_for("asistencias.lista"))

    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        just.archivo_path,
        as_attachment=False,
    )


@justificacion_bp.route("/lista")
@login_required
def lista():
    from sqlalchemy import desc
    justificaciones = (
        Justificacion.query
        .join(Asistencia)
        .order_by(desc(Justificacion.created_at))
        .paginate(page=int(request.args.get("page", 1)), per_page=50, error_out=False)
    )
    return render_template("justificaciones/lista.html", justificaciones=justificaciones)
