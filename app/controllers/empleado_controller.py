"""
app/controllers/empleado_controller.py — CRUD de empleados
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user

from app import db
from app.models.empleado import Empleado
from app.models.horario  import Horario
from app.services        import audit_service

empleado_bp = Blueprint("empleados", __name__, url_prefix="/empleados")


@empleado_bp.route("/")
@login_required
def lista():
    empleados = Empleado.query.order_by(Empleado.apellido).all()
    campanas  = db.session.query(Empleado.campana).distinct().order_by(Empleado.campana).all()
    return render_template(
        "empleados/lista.html",
        empleados=empleados,
        campanas=[c[0] for c in campanas],
        area_sel="",
        busqueda="",
    )


@empleado_bp.route("/nuevo", methods=["GET", "POST"])
@login_required
def nuevo():
    if not current_user.puede_editar():
        flash("No tienes permisos para esta acción.", "danger")
        return redirect(url_for("empleados.lista"))

    if request.method == "POST":
        emp = Empleado(
            dni=request.form["dni"].strip(),
            nombre=request.form["nombre"].strip(),
            apellido=request.form["apellido"].strip(),
            campana=request.form["campana"].strip(),
            cargo=request.form.get("cargo", "").strip(),
            biometrico_id=request.form.get("biometrico_id") or None,
        )
        db.session.add(emp)
        db.session.commit()
        audit_service.Log(
            accion="CREAR",
            descripcion=f"Empleado creado: {emp.nombre_completo} (DNI: {emp.dni})",
            valor_nuevo=emp.to_dict(),
            entidad="empleados",
            entidad_id=emp.id,
        )
        flash(f"Empleado {emp.nombre_completo} creado correctamente.", "success")
        return redirect(url_for("empleados.lista"))

    return render_template("empleados/form.html", empleado=None, titulo="Nuevo Empleado")


@empleado_bp.route("/<int:emp_id>/editar", methods=["GET", "POST"])
@login_required
def editar(emp_id):
    if not current_user.puede_editar():
        flash("No tienes permisos para esta acción.", "danger")
        return redirect(url_for("empleados.lista"))

    emp = db.get_or_404(Empleado, emp_id)
    estado_anterior = emp.to_dict()

    if request.method == "POST":
        emp.dni           = request.form["dni"].strip()
        emp.nombre        = request.form["nombre"].strip()
        emp.apellido      = request.form["apellido"].strip()
        emp.campana       = request.form["campana"].strip()
        emp.cargo         = request.form.get("cargo", "").strip()
        emp.biometrico_id = request.form.get("biometrico_id") or None
        emp.activo        = request.form.get("activo") == "on"
        db.session.commit()

        audit_service.Log(
            accion="MODIFICACION",
            descripcion=f"Empleado modificado: {emp.nombre_completo} (DNI: {emp.dni})",
            valor_anterior=estado_anterior,
            valor_nuevo=emp.to_dict(),
            entidad="empleados",
            entidad_id=emp.id,
        )
        flash("Empleado actualizado correctamente.", "success")
        return redirect(url_for("empleados.lista"))

    return render_template("empleados/form.html", empleado=emp, titulo="Editar Empleado")


@empleado_bp.route("/<int:emp_id>/horarios", methods=["GET", "POST"])
@login_required
def horarios(emp_id):
    emp      = db.get_or_404(Empleado, emp_id)
    horarios = Horario.query.filter_by(empleado_id=emp_id).order_by(Horario.dia_semana).all()

    if request.method == "POST":
        dia  = int(request.form["dia_semana"])
        hora_entrada = request.form["hora_entrada"]
        hora_salida  = request.form["hora_salida"]

        horario = Horario.query.filter_by(empleado_id=emp_id, dia_semana=dia).first()
        if horario is None:
            horario = Horario(empleado_id=emp_id, dia_semana=dia)
            db.session.add(horario)

        from datetime import time
        h_e = time.fromisoformat(hora_entrada)
        h_s = time.fromisoformat(hora_salida)
        horario.hora_entrada       = h_e
        horario.hora_salida        = h_s
        horario.tolerancia_minutos = int(request.form.get("tolerancia", 10))
        horario.activo             = True
        db.session.commit()
        flash("Horario guardado correctamente.", "success")
        return redirect(url_for("empleados.horarios", emp_id=emp_id))

    return render_template("empleados/horarios.html", empleado=emp, horarios=horarios)


@empleado_bp.route("/api/buscar")
@login_required
def api_buscar():
    """Endpoint para autocompletado por DNI o nombre."""
    q = request.args.get("q", "")
    if len(q) < 2:
        return jsonify([])
    like = f"%{q}%"
    emps = Empleado.query.filter(
        Empleado.activo == True,
        db.or_(Empleado.dni.ilike(like), Empleado.nombre.ilike(like), Empleado.apellido.ilike(like))
    ).limit(10).all()
    return jsonify([e.to_dict() for e in emps])
