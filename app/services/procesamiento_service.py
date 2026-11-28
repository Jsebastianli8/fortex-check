"""
app/services/procesamiento_service.py
Cruce de marcaciones biomÃ©tricas vs horarios asignados.

Estrategia RAM-safe:
  - Procesa en chunks de CHUNK_SIZE registros para no saturar la memoria
  - Usa upsert (INSERT ... ON DUPLICATE KEY UPDATE) para idempotencia
  - LÃ³gica: si entrada_real > entrada_esperada + tolerancia â†’ TARDANZA

REFACTORIZADO: Funciones renombradas a CamelCase (v2.0)
"""
import logging
from datetime import date, datetime, timedelta
from typing import Optional, Tuple

from sqlalchemy import text
from app import db
from app.models.empleado  import Empleado
from app.models.horario   import Horario
from app.models.marcacion import Marcacion
from app.models.asistencia import Asistencia

log = logging.getLogger(__name__)

CHUNK_SIZE = 500   # Registros por chunk â€” ajustable


def ProcesarRango(fecha_inicio: date, fecha_fin: date) -> dict:
    """
    Procesa las marcaciones en el rango [fecha_inicio, fecha_fin] y genera
    o actualiza los registros de asistencia.

    Retorna: dict con contadores {presentes, tardanzas, faltas, sin_horario, procesados}
    """
    contadores = {"presentes": 0, "tardanzas": 0, "faltas": 0, "sin_horario": 0, "procesados": 0}

    # Obtener lista de dÃ­as en el rango
    dias = _GenerarDias(fecha_inicio, fecha_fin)

    for dia in dias:
        dia_semana = dia.weekday()  # 0=Lunes â€¦ 6=Domingo â€” validado en rango [0, 6]

        # Cargar solo los empleados con horario ese dÃ­a (chunk por pÃ¡gina)
        offset = 0
        while True:
            horarios_dia = (
                Horario.query
                .filter_by(dia_semana=dia_semana, activo=True)
                .join(Empleado)
                .filter(Empleado.activo == True)
                .offset(offset)
                .limit(CHUNK_SIZE)
                .all()
            )
            if not horarios_dia:
                break

            for horario in horarios_dia:
                resultado = _ProcesarEmpleadoDia(horario, dia)
                contadores[resultado] += 1
                contadores["procesados"] += 1

            db.session.commit()   # Commit por chunk para liberar memoria
            offset += CHUNK_SIZE

    return contadores


def ProcesarMarcacionEnVivo(biometrico_id: int, timestamp: datetime):
    """
    Procesa inmediatamente la asistencia para un empleado especÃ­fico tras una marcaciÃ³n en vivo.
    Actualiza la tabla 'asistencias' calculando el estado (Presente/Tardanza).
    """
    dia = timestamp.date()
    dia_semana = dia.weekday()
    
    # Buscar empleado por biometrico_id
    emp = Empleado.query.filter_by(biometrico_id=biometrico_id, activo=True).first()
    if not emp:
        # El empleado no existe en el catálogo maestro. Crear registro preliminar.
        emp = Empleado(
            dni=f"UNK-{biometrico_id}",
            nombre="Usuario",
            apellido="No Registrado",
            campana="Sin Asignar",
            cargo="N/A",
            biometrico_id=biometrico_id,
            activo=True
        )
        db.session.add(emp)
        db.session.commit()
        
        # Registrar en asistencias con estado "sin_horario" (compatible con Enum actual)
        asistencia = Asistencia(
            empleado_id=emp.id,
            fecha=dia,
            estado="sin_horario",
            hora_entrada_real=timestamp.time()
        )
        db.session.add(asistencia)
        db.session.commit()
        return
        
    # Buscar horario del empleado para hoy
    horario = Horario.query.filter_by(empleado_id=emp.id, dia_semana=dia_semana, activo=True).first()
    if not horario:
        # Si no tiene horario, igual guardamos la marca como "sin_horario"
        asistencia = Asistencia.query.filter_by(empleado_id=emp.id, fecha=dia).first()
        if not asistencia:
            asistencia = Asistencia(
                empleado_id=emp.id,
                fecha=dia,
                estado="sin_horario",
                hora_entrada_real=timestamp.time()
            )
            db.session.add(asistencia)
            db.session.commit()
        return
        
    # Actualizar asistencia con reglas de negocio normales
    _ProcesarEmpleadoDia(horario, dia)
    db.session.commit()



def _ProcesarEmpleadoDia(horario: Horario, dia: date) -> str:
    """
    Cruza las marcaciones de un empleado en un dÃ­a con su horario.
    Retorna el estado resultante como string.
    """
    empleado_id = horario.empleado_id

    # Buscar marcaciones del dÃ­a (00:00 a 23:59)
    inicio_dia = datetime.combine(dia, datetime.min.time())
    fin_dia    = datetime.combine(dia, datetime.max.time())

    marcaciones = (
        Marcacion.query
        .filter(
            Marcacion.empleado_id == empleado_id,
            Marcacion.timestamp_marcacion.between(inicio_dia, fin_dia),
        )
        .order_by(Marcacion.timestamp_marcacion.asc())
        .all()
    )

    entradas = [m for m in marcaciones if m.tipo in ("entrada", "desconocido")]
    salidas  = [m for m in marcaciones if m.tipo == "salida"]

    m_entrada = entradas[0] if entradas else None
    m_salida  = salidas[-1] if salidas else None

    # â”€â”€ CÃ¡lculo de estado â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    estado, minutos_retraso = _CalcularEstado(horario, m_entrada)

    hora_entrada_real = m_entrada.timestamp_marcacion.time() if m_entrada else None
    hora_salida_real  = m_salida.timestamp_marcacion.time()  if m_salida  else None

    # â”€â”€ Upsert en asistencias â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    asistencia = Asistencia.query.filter_by(
        empleado_id=empleado_id, fecha=dia
    ).first()

    if asistencia is None:
        asistencia = Asistencia(empleado_id=empleado_id, fecha=dia)
        db.session.add(asistencia)

    # Solo actualiza si no estÃ¡ justificado (protege cambios manuales)
    if asistencia.estado != "justificado":
        asistencia.estado           = estado
        asistencia.minutos_retraso  = minutos_retraso
        asistencia.hora_entrada_real = hora_entrada_real
        asistencia.hora_salida_real  = hora_salida_real
        asistencia.marcacion_entrada_id = m_entrada.id if m_entrada else None
        asistencia.marcacion_salida_id  = m_salida.id  if m_salida  else None

    # Marcar marcaciones como procesadas
    for m in marcaciones:
        m.procesado = True

    return estado


def _CalcularEstado(horario: Horario, m_entrada: Optional[Marcacion]) -> Tuple[str, int]:
    """
    Aplica la lÃ³gica de negocio:
        - Sin marcaciÃ³n â†’ FALTA
        - entrada_real <= entrada_esperada + tolerancia â†’ PRESENTE
        - entrada_real > entrada_esperada + tolerancia â†’ TARDANZA
    """
    if m_entrada is None:
        return "falta", 0

    tolerancia = timedelta(minutes=horario.tolerancia_minutos)
    entrada_esperada = datetime.combine(
        m_entrada.timestamp_marcacion.date(),
        horario.hora_entrada,
    )
    limite_puntual = entrada_esperada + tolerancia
    diferencia     = m_entrada.timestamp_marcacion - entrada_esperada
    minutos_retraso = max(0, int(diferencia.total_seconds() / 60))

    if m_entrada.timestamp_marcacion <= limite_puntual:
        return "presente", 0
    else:
        return "tardanza", minutos_retraso


def _GenerarDias(fecha_inicio: date, fecha_fin: date):
    """
    Genera todos los dÃ­as en el rango [inicio, fin] inclusive.
    dia_semana resultante siempre en [0, 6] (0=Lunes, 6=Domingo).
    """
    actual = fecha_inicio
    while actual <= fecha_fin:
        yield actual
        actual += timedelta(days=1)


def ImportarMarcacionesDesdeLista(registros: list) -> Tuple[int, int, list]:
    """
    Persiste una lista de dicts de marcaciones (output de biometrico_service)
    en la tabla marcaciones, haciendo JOIN por biometrico_id.

    Retorna: (insertados, omitidos_duplicados, errores)
    """
    insertados = 0
    omitidos   = 0
    errores    = []

    # Cachear mapa biometrico_id â†’ empleado_id para evitar N queries
    empleados_map = {
        e.biometrico_id: e.id
        for e in Empleado.query.filter(Empleado.biometrico_id.isnot(None)).all()
    }

    for i, r in enumerate(registros):
        try:
            bio_id = r.get("biometrico_id")
            emp_id = empleados_map.get(bio_id)
            if emp_id is None:
                errores.append(f"Registro {i}: biometrico_id={bio_id} no encontrado en empleados")
                continue

            # Verificar duplicado exacto
            existe = Marcacion.query.filter_by(
                empleado_id=emp_id,
                timestamp_marcacion=r["timestamp"],
                tipo=r["tipo"],
            ).first()
            if existe:
                omitidos += 1
                continue

            m = Marcacion(
                empleado_id=emp_id,
                timestamp_marcacion=r["timestamp"],
                tipo=r["tipo"],
                fuente=r.get("fuente", "csv"),
                biometrico_id=bio_id,
            )
            db.session.add(m)
            insertados += 1

            # Commit por chunks
            if insertados % CHUNK_SIZE == 0:
                db.session.commit()
                log.info(f"Chunk guardado: {insertados} marcaciones insertadas.")

        except Exception as e:
            errores.append(f"Registro {i}: {e}")

    db.session.commit()
    log.info(f"Import completo: {insertados} insertadas, {omitidos} omitidas, {len(errores)} errores.")
    return insertados, omitidos, errores

