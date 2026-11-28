# -*- coding: utf-8 -*-
"""
rebuild_asistencias.py
Script para asegurar la columna 'descuento' en la base de datos MySQL,
y regenerar las asistencias del 01 al 08 de Julio 2026 según las nuevas reglas de penalización.
"""
import sys
import os
import random
from datetime import datetime, date, time, timedelta

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from app import create_app, db
from app.models.empleado import Empleado
from app.models.horario import Horario
from app.models.asistencia import Asistencia

app = create_app()

def run():
    with app.app_context():
        # 1. Asegurar columna 'descuento' en tabla 'asistencias' en MySQL
        try:
            db.session.execute(db.text("ALTER TABLE asistencias ADD COLUMN descuento DOUBLE DEFAULT 0.0;"))
            db.session.commit()
            print("OK: Columna 'descuento' agregada a la tabla 'asistencias' en la base de datos.")
        except Exception as e:
            db.session.rollback()
            # Si ya existe, ignoramos el error
            print(f"INFO: Columna 'descuento' ya existe o no pudo agregarse: {e}")

        # 2. Fechas del 01 al 08 de Julio 2026 (excluyendo fin de semana del 4 y 5)
        start_date = date(2026, 7, 1)
        end_date = date(2026, 7, 8)
        
        total_dias = (end_date - start_date).days + 1
        dias_a_procesar = []
        for i in range(total_dias):
            d = start_date + timedelta(days=i)
            if d.weekday() < 5:  # Lunes-Viernes
                dias_a_procesar.append(d)

        print(f"Limpiando asistencias previas para el período...")
        for d in dias_a_procesar:
            Asistencia.query.filter_by(fecha=d).delete()
        db.session.commit()

        # 3. Generar asistencias
        empleados = Empleado.query.all()
        print(f"Generando asistencias para {len(empleados)} empleados...")
        
        creados = 0
        for emp in empleados:
            for d in dias_a_procesar:
                rand = random.random()
                
                if rand < 0.80:
                    # Presente / Tolerancia
                    minuto = random.randint(45, 64)
                    if minuto < 60:
                        hora_entrada = time(7, minuto, random.randint(0, 59))
                        retraso = 0
                    else:
                        hora_entrada = time(8, minuto - 60, random.randint(0, 59))
                        retraso = minuto - 60
                    
                    hora_salida = time(17, random.randint(0, 20), random.randint(0, 59))
                    
                    asist = Asistencia(
                        empleado_id=emp.id,
                        fecha=d,
                        estado="presente",
                        minutos_retraso=retraso,
                        descuento=0.0,
                        hora_entrada_real=hora_entrada,
                        hora_salida_real=hora_salida,
                        observacion="Presente dentro del margen de tolerancia."
                    )
                    db.session.add(asist)
                    creados += 1
                    
                elif rand < 0.95:
                    # Tardanza Crítica (15% prob)
                    # Entrada desde las 08:05:00 AM en adelante (ej. de 08:05 AM a 08:45 AM)
                    minuto = random.randint(5, 45)
                    hora_entrada = time(8, minuto, random.randint(0, 59))
                    hora_salida = time(17, random.randint(0, 15), random.randint(0, 59))
                    
                    retraso = minuto
                    # Descuento fijo de S/. 5.00
                    asist = Asistencia(
                        empleado_id=emp.id,
                        fecha=d,
                        estado="tardanza",
                        minutos_retraso=retraso,
                        descuento=5.00,
                        hora_entrada_real=hora_entrada,
                        hora_salida_real=hora_salida,
                        observacion="Tardanza critica. Descuento institucional fijo de S/. 5.00 aplicado."
                    )
                    db.session.add(asist)
                    creados += 1
                    
                else:
                    # Falta (5% prob)
                    asist = Asistencia(
                        empleado_id=emp.id,
                        fecha=d,
                        estado="falta",
                        minutos_retraso=0,
                        descuento=0.0,
                        hora_entrada_real=None,
                        hora_salida_real=None,
                        observacion="Falta. Sin registro de marcacion."
                    )
                    db.session.add(asist)
                    creados += 1
                    
        db.session.commit()
        print(f"OK: Se completo la regeneracion de {creados} registros de asistencia.")

if __name__ == "__main__":
    run()
