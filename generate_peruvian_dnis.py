# -*- coding: utf-8 -*-
"""
generate_peruvian_dnis.py
Script para regenerar los DNI de todos los empleados con un formato peruano real:
8 dígitos, comenzando con 7 u 8 de forma aleatoria y única.
"""
import sys
import os
import random

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from app import create_app, db
from app.models.empleado import Empleado

app = create_app()

def run():
    with app.app_context():
        print("Iniciando regeneración de DNIs peruanos reales...")
        empleados = Empleado.query.all()
        
        used_dnis = set()
        
        # Primero recolectar DNIs existentes que no sean secuenciales del seed para no repetir
        for emp in empleados:
            if len(emp.dni) == 8 and (emp.dni.startswith('7') or emp.dni.startswith('8')):
                used_dnis.add(emp.dni)
                
        actualizados = 0
        for emp in empleados:
            # Generar DNI real peruano
            while True:
                first_digit = random.choice(['7', '8'])
                remaining_digits = "".join([str(random.randint(0, 9)) for _ in range(7)])
                nuevo_dni = first_digit + remaining_digits
                
                if nuevo_dni not in used_dnis:
                    used_dnis.add(nuevo_dni)
                    break
            
            dni_anterior = emp.dni
            emp.dni = nuevo_dni
            actualizados += 1
            print(f"Empleado ID {emp.biometrico_id or emp.id}: {emp.nombre_completo} -> DNI anterior: {dni_anterior} | Nuevo DNI: {nuevo_dni}")
            
        db.session.commit()
        print(f"Se actualizaron {actualizados} DNIs con formato peruano real (8 dígitos, inicial 7 u 8).")

if __name__ == "__main__":
    run()
