# -*- coding: utf-8 -*-
"""
inject_data.py
Script para mapear personal desde el catálogo real e inyectar datos de simulación
histórica para la evaluación técnica (Julio 2026).
"""
import sys
import os
import random
from datetime import datetime, date, time, timedelta

# Ajustar ruta de importación
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from app import create_app, db
from app.models.empleado import Empleado
from app.models.horario import Horario
from app.models.asistencia import Asistencia
from app.models.marcacion import Marcacion

app = create_app()

areas = [
    "Recursos Humanos", "Cobranzas", "Móviles", "Validación", "Back Data", 
    "Reclutamiento", "Sistemas", "Auditoría", "Calidad", "Limpieza", 
    "Contabilidad", "Marketing", "Ventas", "Seguimiento"
]

mapping = [
    {"id": 13, "nombre": "MARIA DEL PILAR QUISPE"}, {"id": 14, "nombre": "ROSIO PEREZ MERCEDES"},
    {"id": 15, "nombre": "ELIZABETH ZAVALA ALEGRE"}, {"id": 16, "nombre": "GISELL VERA JARA"},
    {"id": 17, "nombre": "ANTHONY RAMOS LINARES"}, {"id": 18, "nombre": "ANETTE FERNANDA SALINA V"},
    {"id": 19, "nombre": "AROA ASHLY PAZOS SOPLIN"}, {"id": 20, "nombre": "JUANA IRIS ECHARRI DOMÍ"},
    {"id": 21, "nombre": "JONATHAN MANUEL GUZMÁN"}, {"id": 22, "nombre": "ARNOLD AARON IZQUIERDO M"},
    {"id": 23, "nombre": "JHENYFER ELVIRA DURAND Y"}, {"id": 25, "nombre": "MILUSCA VELÁSQUEZ"},
    {"id": 26, "nombre": "NATALY FIORELA GÓMEZ"}, {"id": 27, "nombre": "RONAL RONY MÉNDEZ NA"},
    {"id": 28, "nombre": "CHILICAHUA MANIHUARI"}, {"id": 30, "nombre": "NISSY SUJEY QUISPE IN"},
    {"id": 31, "nombre": "ANALLELY FERNANDA GRANDA"}, {"id": 32, "nombre": "AVRIL YHADIRA ALIAGA PER"},
    {"id": 33, "nombre": "MARYORIE VICTORIA SAM"}, {"id": 34, "nombre": "YESENIA JARA ESPINOZ"},
    {"id": 35, "nombre": "JOSIAS"}, {"id": 36, "nombre": "ANGELA YANIBELL PASCO AL"},
    {"id": 37, "nombre": "JOSEPH JOSUÉ MOTTA F"}, {"id": 40, "nombre": "ERIKA BRIGITTE MEGO R"},
    {"id": 41, "nombre": "ANDREW FREDDY ALONSO"}, {"id": 44, "nombre": "SUEHELEN VIVIANA CUMP"},
    {"id": 45, "nombre": "AYANIRA NIKOL VENTURA"}, {"id": 46, "nombre": "CAROLYN PATRICIA LUZU"},
    {"id": 47, "nombre": "JHOJAN LLIBRAND RIVER"}, {"id": 48, "nombre": "LORENLEY CHAPOÑAN DO"},
    {"id": 49, "nombre": "LEVI MELO ÁRTICA AYA"}, {"id": 50, "nombre": "KATHERINE ANABEL ARTE"},
    {"id": 51, "nombre": "ALBERTO ESCUDERO VÁS"}, {"id": 52, "nombre": "FLAVIO ANDRÉ MARIANO"},
    {"id": 53, "nombre": "LUIS FRANK MELÉNDEZ"}, {"id": 55, "nombre": "JHONELY PEREZ SILVA"},
    {"id": 56, "nombre": "MAX BRYAN PINEDO MALQ"}, {"id": 64, "nombre": "MISAEL JOSÉ CANAVAL"},
    {"id": 65, "nombre": "ANDRES RODOLFO JAMANCA R"}, {"id": 66, "nombre": "ANDERSON JAIR DELGADO LI"},
    {"id": 67, "nombre": "CRISTEL"}, {"id": 68, "nombre": "XIOMARA ADALI YARIN NU^"},
    {"id": 69, "nombre": "EDWARD DIEGO FÉLIX VEL"}, {"id": 70, "nombre": "AMIR RASHED NUE PLAZA"},
    {"id": 71, "nombre": "MYHA DENISSE CASTILLO DE"}, {"id": 72, "nombre": "JOSEPH JOSUE MOTTA FLORE"},
    {"id": 73, "nombre": "RAUL RENATO"}, {"id": 74, "nombre": "LEYDI ROSAURA MEDINA CAN"},
    {"id": 75, "nombre": "KEVIN"}, {"id": 76, "nombre": "ANDRE JOSHUA FABIÁN LLA"},
    {"id": 77, "nombre": "JASMIN LESLI RODRIGUEZ M"}, {"id": 80, "nombre": "JOSELIN YAMILET SIPAN VI"},
    {"id": 81, "nombre": "MARJORIE ANDREA PEÑA GO"}, {"id": 82, "nombre": "JHOEL JEREMIS VILCACHAGU"},
    {"id": 83, "nombre": "JEAMPIER OSWALDO DÁVILA"}, {"id": 84, "nombre": "ELÍAS JOEL RUIZ PANTA"},
    {"id": 85, "nombre": "YAZURI TIFFANI CHUMPITAZ"}, {"id": 86, "nombre": "CARMEN EMILIA MAMANI CÓ"},
    {"id": 88, "nombre": "LESLY ESTEFANY JIMÉNEZ"}, {"id": 90, "nombre": "LUIS ENRIQUE QUILLAS CAH"},
    {"id": 91, "nombre": "HERNÁN EMILIO ALESSANDR"}, {"id": 92, "nombre": "KEIKO NOHELIA MÁRQUEZ P"},
    {"id": 93, "nombre": "ANETTE FERNANDA SALINAS"}, {"id": 94, "nombre": "BRISE NICOL MANRIQUE CAV"},
    {"id": 95, "nombre": "ANDERSSON JULINHIO MART"}, {"id": 96, "nombre": "CRISSEL MAGERLY CHIRA AN"},
    {"id": 98, "nombre": "MARIA DEL PILAR SALAZAR"}, {"id": 99, "nombre": "ELIÚ CALEB BERNA BASILI"},
    {"id": 100, "nombre": "GUISELL CALDERÓN ROJAS"}, {"id": 101, "nombre": "EDUARDO ALFREDO ARDILES"},
    {"id": 102, "nombre": "MAYRA ALEJANDRA ASENCIOS"}, {"id": 103, "nombre": "ANTUANET ALEXANDRA ORMAE"},
    {"id": 104, "nombre": "MANUEL JOSHUA CAMPOZ LAY"}, {"id": 105, "nombre": "MARCO ANTONIO SOLÓRZANO"},
    {"id": 106, "nombre": "NICOLE FABIANA FLORES AG"}, {"id": 107, "nombre": "TERESITA DE JESUS ZAVALE"},
    {"id": 108, "nombre": "ALEXANDRA ANAIS MEDINA M"}, {"id": 109, "nombre": "ASTRID MASSIEL LATORRE"},
    {"id": 167, "nombre": "ARIANA BELLIDO"}, {"id": 375, "nombre": "GIOMAR ELDER"},
    {"id": 377, "nombre": "CONSUELO ABAD CCAHUANA"}, {"id": 401, "nombre": "BETTY ARACELLY"},
    {"id": 435, "nombre": "NISSY SUJEY QUISPE INGA"}, {"id": 460, "nombre": "JOSELINE BRIGITTE"},
    {"id": 498, "nombre": "VICTORIA ELIZABETH"}, {"id": 500, "nombre": "JUAN PABLO ISAAC"},
    {"id": 510, "nombre": "ANTHONY ALBERTO"}, {"id": 513, "nombre": "ANDY"},
    {"id": 514, "nombre": "ISIS NISA"}, {"id": 519, "nombre": "KENDY SAUL"},
    {"id": 520, "nombre": "JOSUE PAOLO"}, {"id": 540, "nombre": "JERIK JAFET"},
    {"id": 541, "nombre": "NAYELY"}, {"id": 545, "nombre": "LUZ CLARITA"},
    {"id": 550, "nombre": "JUAN DIEGO"}, {"id": 553, "nombre": "ANDREA LILIANA"},
    {"id": 564, "nombre": "CRISTOFER ALEXANDER"}, {"id": 584, "nombre": "MILAGROS ANDREA"},
    {"id": 585, "nombre": "RENATTO FRANCO"}, {"id": 586, "nombre": "JORGE IGNACIO"}
]

def split_full_name(full_name):
    parts = full_name.strip().split()
    if len(parts) == 1:
        return parts[0], "S/A"
    elif len(parts) == 2:
        return parts[0], parts[1]
    else:
        # Last word as lastname, previous words as name
        return " ".join(parts[:-1]), parts[-1]

def run():
    with app.app_context():
        print("Iniciando inyección de datos de prueba...")
        
        # 1. Configurar generador de DNI
        dni_counter = [90000001]
        def get_next_dni():
            while True:
                dni_str = f"{dni_counter[0]:08d}"
                exists = Empleado.query.filter_by(dni=dni_str).first()
                if not exists:
                    dni_counter[0] += 1
                    return dni_str
                dni_counter[0] += 1

        # 2. Mapear y procesar empleados
        for item in mapping:
            bio_id = item["id"]
            full_name = item["nombre"]
            nombre, apellido = split_full_name(full_name)
            
            # Buscar por ID Biométrico
            emp = Empleado.query.filter_by(biometrico_id=bio_id).first()
            
            if emp:
                # Si es un usuario genérico, actualizamos su nombre
                if "no registrado" in emp.nombre.lower() or "unk" in emp.nombre.lower() or "no registrado" in emp.apellido.lower():
                    emp.nombre = nombre
                    emp.apellido = apellido
                    print(f"Actualizado empleado genérico ID {bio_id} -> {emp.nombre_completo}")
            else:
                # No existe, crear uno nuevo
                dni_seq = get_next_dni()
                # Distribuir equitativamente en las áreas
                area_random = random.choice(areas)
                emp = Empleado(
                    dni=dni_seq,
                    nombre=nombre,
                    apellido=apellido,
                    campana=area_random,
                    biometrico_id=bio_id,
                    cargo="Asesor",
                    activo=True
                )
                db.session.add(emp)
                print(f"Creado nuevo empleado ID {bio_id} -> {emp.nombre_completo} (Área: {area_random}, DNI: {dni_seq})")
        
        db.session.commit()
        
        # 3. Asignar Horario (08:00 AM a 05:00 PM) para todos los empleados creados/actualizados
        # Días de Lunes a Viernes (0 a 4)
        for emp in Empleado.query.all():
            for dia in range(5): # 0=Lunes...4=Viernes
                h_exists = Horario.query.filter_by(empleado_id=emp.id, dia_semana=dia).first()
                if not h_exists:
                    horario = Horario(
                        empleado_id=emp.id,
                        dia_semana=dia,
                        hora_entrada=time(8, 0, 0),
                        hora_salida=time(17, 0, 0),
                        tolerancia_minutos=10,
                        activo=True
                    )
                    db.session.add(horario)
        db.session.commit()
        print("Horarios asignados para todos los empleados.")

        # 4. Inyección de Asistencia Histórica (01 al 08 de Julio 2026)
        # Omitir sábado 4 y domingo 5 de Julio
        start_date = date(2026, 7, 1)
        end_date = date(2026, 7, 8)
        
        total_dias = (end_date - start_date).days + 1
        dias_a_procesar = []
        for i in range(total_dias):
            d = start_date + timedelta(days=i)
            # 0=Lunes...6=Domingo. 5=Sábado, 6=Domingo
            if d.weekday() < 5:
                dias_a_procesar.append(d)
        
        # Eliminar asistencias/marcaciones previas en el rango para evitar duplicados si se vuelve a correr
        for d in dias_a_procesar:
            Asistencia.query.filter_by(fecha=d).delete()
        db.session.commit()
        
        print(f"Simulando asistencias para los días: {[d.strftime('%Y-%m-%d') for d in dias_a_procesar]}")
        
        todos_empleados = Empleado.query.all()
        
        asistencias_creadas = 0
        for emp in todos_empleados:
            for d in dias_a_procesar:
                # Simular marcación
                rand = random.random()
                
                if rand < 0.80:
                    # Presente (80%)
                    entrada_min = random.randint(45, 59)
                    hora_entrada = time(7, entrada_min, random.randint(0, 59))
                    hora_salida = time(17, random.randint(0, 15), random.randint(0, 59))
                    
                    asist = Asistencia(
                        empleado_id=emp.id,
                        fecha=d,
                        estado="presente",
                        minutos_retraso=0,
                        hora_entrada_real=hora_entrada,
                        hora_salida_real=hora_salida,
                        observacion="Asistencia regular simulada."
                    )
                    db.session.add(asist)
                    asistencias_creadas += 1
                
                elif rand < 0.95:
                    # Tardanza (15%)
                    # Entrada entre 08:01 AM y 08:35 AM
                    entrada_min = random.randint(1, 35)
                    hora_entrada = time(8, entrada_min, random.randint(0, 59))
                    hora_salida = time(17, random.randint(0, 10), random.randint(0, 59))
                    
                    retraso_min = entrada_min
                    penalizacion = retraso_min * 0.15
                    
                    asist = Asistencia(
                        empleado_id=emp.id,
                        fecha=d,
                        estado="tardanza",
                        minutos_retraso=retraso_min,
                        hora_entrada_real=hora_entrada,
                        hora_salida_real=hora_salida,
                        observacion=f"Tardanza directa detectada de {retraso_min} min. Penalización de S/. {penalizacion:.2f} aplicada."
                    )
                    db.session.add(asist)
                    asistencias_creadas += 1
                
                else:
                    # Falta (5%)
                    asist = Asistencia(
                        empleado_id=emp.id,
                        fecha=d,
                        estado="falta",
                        minutos_retraso=0,
                        hora_entrada_real=None,
                        hora_salida_real=None,
                        observacion="Sin marcación registrada."
                    )
                    db.session.add(asist)
                    asistencias_creadas += 1

        db.session.commit()
        print(f"Se crearon {asistencias_creadas} registros de asistencia exitosamente.")
        print("Inyección completada al 100%. Ready.")

if __name__ == "__main__":
    run()
