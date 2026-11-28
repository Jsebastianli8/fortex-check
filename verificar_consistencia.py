#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
verificar_consistencia.py
Herramienta de diagnóstico y auditoría de consistencia de datos entre
el almacenamiento primario local (MySQL / XAMPP) y la nube (Supabase Cloud).

Métricas calculadas:
  - Latencia de consulta en milisegundos (MySQL vs Supabase)
  - Conteo total de registros en la tabla 'asistencias'
  - Últimos 3 registros insertados en ambos orígenes
  - Porcentaje de Replicación Cloud (PRC) para validación de hipótesis de tesis
"""

import os
import sys
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

# Configuración de salida UTF-8 en terminales de Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import pymysql
import pymysql.cursors

try:
    from supabase import create_client, Client
except ImportError:
    Client = None


def format_ms(val: float) -> str:
    return f"{val:.2f} ms"


def obtener_datos_mysql() -> Tuple[Optional[int], List[Dict[str, Any]], float, Optional[str]]:
    """
    Conecta a MySQL local y obtiene el conteo total y los últimos 3 registros
    de la tabla 'asistencias'.
    Retorna: (total_registros, ultimos_3, latencia_ms, error)
    """
    host = os.getenv("DB_HOST", "localhost")
    port = int(os.getenv("DB_PORT", 3306))
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "")
    database = os.getenv("DB_NAME", "fortex_check")

    t_inicio = time.perf_counter()
    try:
        connection = pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database=database,
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=5,
        )
        with connection:
            with connection.cursor() as cursor:
                # Conteo total
                cursor.execute("SELECT COUNT(*) AS total FROM asistencias")
                row_count = cursor.fetchone()
                total = row_count["total"] if row_count else 0

                # Últimos 3 registros ordenados por id descendente
                cursor.execute("SELECT * FROM asistencias ORDER BY id DESC LIMIT 3")
                registros = cursor.fetchall()

        latencia_ms = (time.perf_counter() - t_inicio) * 1000
        return total, registros, latencia_ms, None

    except Exception as e:
        latencia_ms = (time.perf_counter() - t_inicio) * 1000
        return None, [], latencia_ms, str(e)


def obtener_datos_supabase() -> Tuple[Optional[int], List[Dict[str, Any]], float, Optional[str]]:
    """
    Conecta a Supabase Cloud usando el cliente oficial y obtiene el conteo
    y los últimos 3 registros de la tabla 'asistencias'.
    Retorna: (total_registros, ultimos_3, latencia_ms, error)
    """
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_KEY", "").strip()

    if not url or not key:
        return None, [], 0.0, "SUPABASE_URL o SUPABASE_KEY no están definidas en .env"

    t_inicio = time.perf_counter()
    try:
        from supabase import create_client
        cliente: Client = create_client(url, key)

        # Consulta con count exacto y últimos 3 registros ordenados por id desc
        res = (
            cliente.table("asistencias")
            .select("*", count="exact")
            .order("id", desc=True)
            .limit(3)
            .execute()
        )

        latencia_ms = (time.perf_counter() - t_inicio) * 1000
        total = res.count if res.count is not None else len(res.data)
        return total, res.data or [], latencia_ms, None

    except Exception as e:
        latencia_ms = (time.perf_counter() - t_inicio) * 1000
        return None, [], latencia_ms, str(e)


def formatear_registro_mysql(r: Dict[str, Any]) -> str:
    """Resume los campos clave de un registro de asistencia en MySQL."""
    reg_id = r.get("id")
    emp_id = r.get("empleado_id")
    fecha = str(r.get("fecha", ""))
    estado = r.get("estado", "")
    hora_ent = str(r.get("hora_entrada_real") or "-")
    hora_sal = str(r.get("hora_salida_real") or "-")
    verif = r.get("tipo_verificacion") or "N/A"
    return (
        f"ID: {reg_id:<6} | EmpID: {emp_id:<4} | Fecha: {fecha:<10} | "
        f"Estado: {estado:<11} | E/S: {hora_ent}/{hora_sal} | Verif: {verif}"
    )


def formatear_registro_supabase(r: Dict[str, Any]) -> str:
    """Resume los campos clave de un registro de asistencia en Supabase."""
    reg_id = r.get("id")
    emp_id = r.get("empleado_id")
    ts = str(r.get("timestamp_marcacion", ""))
    # Acortar timestamp si es muy largo
    if "T" in ts:
        ts = ts.replace("T", " ")[:19]
    tipo = r.get("tipo", "")
    fuente = r.get("fuente", "")
    verif = r.get("tipo_verificacion", "")
    return (
        f"ID: {reg_id:<6} | EmpID: {emp_id:<4} | Timestamp: {ts:<19} | "
        f"Tipo: {tipo:<8} | Fuente: {fuente:<7} | Verif: {verif}"
    )


def imprimir_reporte_auditoria():
    ancho = 80
    print("=" * ancho)
    print("      AUDITORÍA DE CONSISTENCIA Y REPLICACIÓN DE DATOS (FORTEX-CHECK)      ".center(ancho))
    print(f"      Fecha y Hora de Diagnóstico: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}      ".center(ancho))
    print("=" * ancho)

    # 1. Auditoría MySQL Local
    print("\n[1] ALMACENAMIENTO PRIMARIO (MySQL Local / XAMPP)")
    print("-" * ancho)
    db_host = os.getenv("DB_HOST", "localhost")
    db_name = os.getenv("DB_NAME", "fortex_check")
    print(f" • Destino : mysql://{db_host}:{os.getenv('DB_PORT', '3306')}/{db_name}")
    print(f" • Tabla   : asistencias")

    total_mysql, regs_mysql, lat_mysql, err_mysql = obtener_datos_mysql()
    if err_mysql:
        print(f" ❌ ERROR AL CONECTAR A MYSQL: {err_mysql}")
    else:
        print(f" • Conteo Total : {total_mysql:,} registros")
        print(f" • Latencia     : {format_ms(lat_mysql)}")
        print(f" • Últimos 3 registros insertados:")
        if regs_mysql:
            for idx, r in enumerate(regs_mysql, 1):
                print(f"   [{idx}] {formatear_registro_mysql(r)}")
        else:
            print("   (La tabla está vacía)")

    # 2. Auditoría Supabase Cloud
    print("\n[2] PERSISTENCIA EN NUBE (Supabase PostgreSQL)")
    print("-" * ancho)
    supa_url = os.getenv("SUPABASE_URL", "No configurado")
    print(f" • Endpoint: {supa_url}")
    print(f" • Tabla   : asistencias")

    total_supa, regs_supa, lat_supa, err_supa = obtener_datos_supabase()
    if err_supa:
        print(f" ❌ ERROR AL CONECTAR A SUPABASE: {err_supa}")
    else:
        print(f" • Conteo Total : {total_supa:,} registros")
        print(f" • Latencia     : {format_ms(lat_supa)}")
        print(f" • Últimos 3 registros insertados:")
        if regs_supa:
            for idx, r in enumerate(regs_supa, 1):
                print(f"   [{idx}] {formatear_registro_supabase(r)}")
        else:
            print("   (La tabla está vacía)")

    # 3. Métrica de Consistencia y Tesis
    print("\n[3] MÉTRICAS DE REPLICACIÓN Y RENDIMIENTO (EVALUACIÓN DE TESIS)")
    print("-" * ancho)

    if total_mysql is not None and total_supa is not None:
        prc = (total_supa / total_mysql * 100) if total_mysql > 0 else 0.0
        diferencia = total_mysql - total_supa

        print(f" • Registros en MySQL Local       : {total_mysql:,}")
        print(f" • Registros en Supabase Cloud    : {total_supa:,}")
        print(f" • Discrepancia Absoluta          : {diferencia:,} registros pendientes/diferenciales")
        print(f" • Porcentaje Replicación Cloud   : {prc:.2f}% (PRC)")

        if prc == 100.0:
            estado_replicacion = "SINCRO COMPLETA (Consistencia estricta 100%)"
        elif prc > 0:
            estado_replicacion = "SINCRO ACTIVA / PARCIAL (Best-effort operacional)"
        else:
            estado_replicacion = "SIN REPLICACIÓN (Tabla Cloud pendiente de carga inicial)"

        print(f" • Estado del Pipeline            : {estado_replicacion}")

        # Comparativa de latencias
        ratio_latencia = (lat_supa / lat_mysql) if lat_mysql > 0 else 0.0
        print(f" • Comparativa de Latencias       : Local {format_ms(lat_mysql)} vs Cloud {format_ms(lat_supa)} ({ratio_latencia:.1f}x)")
    else:
        print(" ⚠️ No se pudo calcular el PRC debido a fallos en uno o ambos extremos de base de datos.")

    print("\n" + "=" * ancho)
    print("                      FIN DEL REPORTE DE AUDITORÍA                     ".center(ancho))
    print("=" * ancho + "\n")


if __name__ == "__main__":
    imprimir_reporte_auditoria()
