"""
app/controllers/asistencia_controller.py
Filtros avanzados + edición con auditoría completa (valor_anterior / valor_nuevo)
"""
from datetime import date, datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, Response, send_file
from flask_login import login_required, current_user

from app import db
from app.models.asistencia import Asistencia
from app.models.empleado   import Empleado
from app.services          import audit_service

asistencia_bp = Blueprint("asistencias", __name__, url_prefix="/asistencias")

ESTADOS_VALIDOS = ["presente", "tardanza", "falta", "justificado", "sin_horario"]


@asistencia_bp.route("/")
@login_required
def lista():
    # ── Filtros desde query params ──────────────────────────────
    hoy         = date.today()
    fecha_inicio = request.args.get("fecha_inicio", hoy.replace(day=1).isoformat())
    fecha_fin    = request.args.get("fecha_fin",    hoy.isoformat())
    area         = request.args.get("area",         "")
    dni          = request.args.get("dni",          "")
    estado       = request.args.get("estado",       "")
    page         = int(request.args.get("page",  1))
    per_page     = int(request.args.get("per_page", 50))

    try:
        fi = date.fromisoformat(fecha_inicio)
        ff = date.fromisoformat(fecha_fin)
    except ValueError:
        fi = hoy.replace(day=1)
        ff = hoy

    query = (
        db.session.query(Asistencia)
        .join(Empleado)
        .filter(Asistencia.fecha.between(fi, ff))
    )
    if area:
        query = query.filter(Empleado.campana == area)
    if dni:
        from sqlalchemy import or_
        try:
            biom_id = int(dni)
            query = query.filter(or_(Empleado.dni == dni, Empleado.biometrico_id == biom_id))
        except ValueError:
            query = query.filter(Empleado.dni == dni)
    if estado:
        query = query.filter(Asistencia.estado == estado)

    query = query.order_by(Asistencia.fecha.desc(), Empleado.apellido)
    paginacion = query.paginate(page=page, per_page=per_page, error_out=False)

    campanas = db.session.query(Empleado.campana).distinct().order_by(Empleado.campana).all()

    return render_template(
        "asistencias/lista.html",
        asistencias=paginacion.items,
        paginacion=paginacion,
        campanas=[c[0] for c in campanas],
        estados=ESTADOS_VALIDOS,
        # Filtros actuales (para repoblar el form)
        filtros={
            "fecha_inicio": fecha_inicio,
            "fecha_fin":    fecha_fin,
            "area":         area,
            "dni":          dni,
            "estado":       estado,
        },
    )


@asistencia_bp.route("/<int:asistencia_id>/editar", methods=["GET", "POST"])
@login_required
def editar(asistencia_id: int):
    if not current_user.puede_editar():
        flash("No tienes permisos para editar asistencias.", "danger")
        return redirect(url_for("asistencias.lista"))

    asistencia = db.get_or_404(Asistencia, asistencia_id)
    estado_anterior = asistencia.to_dict()

    if request.method == "POST":
        nuevo_estado     = request.form.get("estado")
        nueva_observacion = request.form.get("observacion", "").strip()
        nuevo_hora_entrada = request.form.get("hora_entrada_real", "")
        nuevo_hora_salida  = request.form.get("hora_salida_real",  "")

        if nuevo_estado not in ESTADOS_VALIDOS:
            flash("Estado inválido.", "danger")
            return redirect(url_for("asistencias.editar", asistencia_id=asistencia_id))

        asistencia.estado      = nuevo_estado
        asistencia.observacion = nueva_observacion

        from datetime import time
        if nuevo_hora_entrada:
            try:
                asistencia.hora_entrada_real = time.fromisoformat(nuevo_hora_entrada)
            except ValueError:
                pass
        if nuevo_hora_salida:
            try:
                asistencia.hora_salida_real = time.fromisoformat(nuevo_hora_salida)
            except ValueError:
                pass

        db.session.commit()

        estado_nuevo = asistencia.to_dict()
        emp = asistencia.empleado
        audit_service.LogModificacionAsistencia(
            asistencia_antes=estado_anterior,
            asistencia_despues=estado_nuevo,
            empleado_str=emp.nombre_completo if emp else f"id={asistencia.empleado_id}",
        )

        flash("Asistencia actualizada correctamente.", "success")
        return redirect(url_for("asistencias.lista"))

    return render_template("asistencias/editar.html", asistencia=asistencia, estados=ESTADOS_VALIDOS)


@asistencia_bp.route("/api/resumen_dia")
@login_required
def api_resumen_dia():
    """JSON con conteo de estados para una fecha (usado por DataTables dashboard)."""
    dia_str = request.args.get("fecha", date.today().isoformat())
    try:
        dia = date.fromisoformat(dia_str)
    except ValueError:
        dia = date.today()

    from sqlalchemy import func
    filas = (
        db.session.query(Asistencia.estado, func.count(Asistencia.id))
        .filter(Asistencia.fecha == dia)
        .group_by(Asistencia.estado)
        .all()
    )
    return jsonify({estado: total for estado, total in filas})


@asistencia_bp.route("/exportar/excel", methods=["GET"])
@login_required
def exportar_excel():
    hoy         = date.today()
    fecha_inicio = request.args.get("fecha_inicio", hoy.replace(day=1).isoformat())
    fecha_fin    = request.args.get("fecha_fin",    hoy.isoformat())
    area         = request.args.get("area",         "")
    dni          = request.args.get("dni",          "")
    estado       = request.args.get("estado",       "")

    try:
        fi = date.fromisoformat(fecha_inicio)
        ff = date.fromisoformat(fecha_fin)
    except ValueError:
        fi = hoy.replace(day=1)
        ff = hoy

    query = (
        db.session.query(Asistencia)
        .join(Empleado)
        .filter(Asistencia.fecha.between(fi, ff))
    )
    if area:
        query = query.filter(Empleado.campana == area)
    if dni:
        from sqlalchemy import or_
        try:
            biom_id = int(dni)
            query = query.filter(or_(Empleado.dni == dni, Empleado.biometrico_id == biom_id))
        except ValueError:
            query = query.filter(Empleado.dni == dni)
    if estado:
        query = query.filter(Asistencia.estado == estado)

    asistencias = query.order_by(Asistencia.fecha.desc(), Empleado.apellido).all()

    import io
    import pandas as pd
    
    data = []
    for a in asistencias:
        data.append({
            "Fecha": a.fecha.strftime('%d/%m/%Y') if a.fecha else "",
            "DNI / Código": a.empleado.dni if a.empleado else "",
            "Empleado": a.empleado.nombre_completo if a.empleado else "",
            "Área": a.empleado.campana if a.empleado else "",
            "Estado": a.estado.capitalize() if a.estado else "",
            "Entrada Real": a.hora_entrada_real.strftime('%H:%M') if a.hora_entrada_real else "-",
            "Salida Real": a.hora_salida_real.strftime('%H:%M') if a.hora_salida_real else "-",
            "Retraso": f"+{a.minutos_retraso} min" if a.minutos_retraso else "-"
        })
    
    df = pd.DataFrame(data)
    out = io.BytesIO()
    with pd.ExcelWriter(out, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name="Asistencias")
        workbook = writer.book
        worksheet = writer.sheets["Asistencias"]
        
        from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
        
        header_fill = PatternFill(start_color="1D4ED8", end_color="1D4ED8", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
        
        zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        
        thin_border = Border(
            left=Side(style='thin', color='E5E7EB'),
            right=Side(style='thin', color='E5E7EB'),
            top=Side(style='thin', color='E5E7EB'),
            bottom=Side(style='thin', color='E5E7EB')
        )
        
        for col_idx in range(1, len(df.columns) + 1):
            cell = worksheet.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = header_align
            cell.border = thin_border
        
        for row_idx in range(2, len(df) + 2):
            is_even = (row_idx % 2 == 0)
            for col_idx in range(1, len(df.columns) + 1):
                cell = worksheet.cell(row=row_idx, column=col_idx)
                cell.border = thin_border
                if is_even:
                    cell.fill = zebra_fill
        
        for col in worksheet.columns:
            max_len = 0
            col_letter = col[0].column_letter
            for cell in col:
                if cell.value:
                    max_len = max(max_len, len(str(cell.value)))
            worksheet.column_dimensions[col_letter].width = max(max_len + 3, 10)
            
    out.seek(0)
    return send_file(
        out,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="reporte_asistencias.xlsx"
    )


@asistencia_bp.route("/exportar/pdf", methods=["GET"])
@login_required
def exportar_pdf():
    hoy         = date.today()
    fecha_inicio = request.args.get("fecha_inicio", hoy.replace(day=1).isoformat())
    fecha_fin    = request.args.get("fecha_fin",    hoy.isoformat())
    area         = request.args.get("area",         "")
    dni          = request.args.get("dni",          "")
    estado       = request.args.get("estado",       "")

    try:
        fi = date.fromisoformat(fecha_inicio)
        ff = date.fromisoformat(fecha_fin)
    except ValueError:
        fi = hoy.replace(day=1)
        ff = hoy

    query = (
        db.session.query(Asistencia)
        .join(Empleado)
        .filter(Asistencia.fecha.between(fi, ff))
    )
    if area:
        query = query.filter(Empleado.campana == area)
    if dni:
        from sqlalchemy import or_
        try:
            biom_id = int(dni)
            query = query.filter(or_(Empleado.dni == dni, Empleado.biometrico_id == biom_id))
        except ValueError:
            query = query.filter(Empleado.dni == dni)
    if estado:
        query = query.filter(Asistencia.estado == estado)

    asistencias = query.order_by(Asistencia.fecha.desc(), Empleado.apellido).all()

    import io
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, 
        pagesize=landscape(letter), 
        rightMargin=30, 
        leftMargin=30, 
        topMargin=30, 
        bottomMargin=30
    )
    story = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=18,
        textColor=colors.HexColor('#1d4ed8'),
        spaceAfter=6
    )
    meta_style = ParagraphStyle(
        'MetaStyle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        textColor=colors.HexColor('#4b5563'),
        spaceAfter=15
    )

    story.append(Paragraph("REPORTE INSTITUCIONAL DE ASISTENCIAS - FORTEX-CHECK", title_style))
    gen_date = datetime.now().strftime('%d/%m/%Y %H:%M')
    filtro_info = f"Período: {fecha_inicio} al {fecha_fin}"
    if area:
        filtro_info += f" | Área: {area}"
    if dni:
        filtro_info += f" | Filtro: {dni}"
    if estado:
        filtro_info += f" | Estado: {estado.capitalize()}"
    story.append(Paragraph(f"Generado el: {gen_date} | {filtro_info}", meta_style))

    headers = ["FECHA", "DNI / CÓDIGO", "EMPLEADO", "ÁREA", "ESTADO", "ENTRADA REAL", "SALIDA REAL", "RETRASO"]
    table_data = [headers]

    for a in asistencias:
        row = [
            a.fecha.strftime('%d/%m/%Y') if a.fecha else '',
            a.empleado.dni if a.empleado else '',
            a.empleado.nombre_completo if a.empleado else '',
            a.empleado.campana if a.empleado else '',
            a.estado.upper() if a.estado else '',
            a.hora_entrada_real.strftime('%H:%M') if a.hora_entrada_real else '-',
            a.hora_salida_real.strftime('%H:%M') if a.hora_salida_real else '-',
            f"+{a.minutos_retraso} min" if a.minutos_retraso else '-'
        ]
        table_data.append(row)

    col_widths = [60, 80, 180, 110, 60, 80, 80, 82]

    t = Table(table_data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1d4ed8')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 9),
        ('BOTTOMPADDING', (0,0), (-1,0), 8),
        ('TOPPADDING', (0,0), (-1,0), 8),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#e5e7eb')),
        ('FONTNAME', (0,1), (-1,-1), 'Helvetica'),
        ('FONTSIZE', (0,1), (-1,-1), 8.5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f9fafb')]),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,1), (-1,-1), 6),
        ('TOPPADDING', (0,1), (-1,-1), 6),
    ]))
    story.append(t)

    doc.build(story)
    buffer.seek(0)

    return send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="reporte_asistencias.pdf"
    )
