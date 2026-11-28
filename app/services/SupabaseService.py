"""
app/services/SupabaseService.py
Servicio de sincronización con Supabase (persistencia en la nube).

DISEÑO DE RESILIENCIA:
  - La caída de internet o cualquier error de Supabase NO interrumpe el flujo principal.
  - MySQL/XAMPP actúa como almacenamiento primario GARANTIZADO.
  - Supabase es sincronización BEST-EFFORT: falla silenciosamente y registra en log.
  - El cliente se instancia por demanda (_ObtenerCliente) para no fallar en el arranque
    si SUPABASE_URL / SUPABASE_KEY no están configuradas.
"""
import logging
import os
import traceback
from datetime import datetime, timezone
from typing import Optional

log = logging.getLogger(__name__)


class SupabaseService:
    """
    Servicio encargado de sincronizar registros de asistencia en Supabase.

    Variables de entorno requeridas (en .env):
        SUPABASE_URL  — URL del proyecto Supabase (ej. https://xyz.supabase.co)
        SUPABASE_KEY  — Clave anon o service_role del proyecto

    Si las variables no están presentes, todos los métodos retornan
    {"ok": False, "error": "Supabase no configurado"} sin lanzar excepción.
    """

    # Nombre exacto de la tabla en Supabase
    TABLA = "asistencias"

    def _ObtenerCliente(self):
        """
        Instancia y retorna el cliente de Supabase.

        Retorna None si:
          - Las variables de entorno no están configuradas
          - La librería supabase-py no está instalada
          - Cualquier otro error de inicialización
        """
        url = os.getenv("SUPABASE_URL", "").strip()
        key = os.getenv("SUPABASE_KEY", "").strip()

        if not url or not key:
            log.warning(
                "SupabaseService: SUPABASE_URL o SUPABASE_KEY no configuradas. "
                "Agrega estas variables a tu archivo .env para activar la sincronización."
            )
            return None

        try:
            # pyrefly: ignore[missing-import]
            from supabase import create_client
            cliente = create_client(url, key)
            return cliente
        except ImportError:
            log.error(
                "SupabaseService: La librería supabase-py no está instalada. "
                "Ejecuta: pip install supabase"
            )
            return None
        except Exception as e:
            log.error(f"SupabaseService: Error al inicializar el cliente — {e}")
            return None

    def SincronizarAsistencia(self, asistencia_dict: dict) -> dict:
        """
        Sincroniza UN registro de asistencia con la tabla 'asistencias' en Supabase
        mediante inserción directa (.insert).

        GARANTÍA: Este método NUNCA lanza una excepción al caller.
        Si falla (sin internet, credenciales incorrectas, rechazo de Supabase, etc.),
        imprime el error en la terminal de Flask, lo registra en log y retorna
        {"ok": False, "error": "<mensaje>"} permitiendo que el flujo principal continúe.

        Args:
            asistencia_dict: Diccionario con los campos de la asistencia.
                Se mapea y normaliza a las columnas de la tabla 'asistencias':
                  - empleado_id          (int)
                  - timestamp_marcacion  (str ISO-8601)
                  - tipo                 (str: "entrada" / "salida")
                  - fuente               (str: por defecto "manual")
                  - tipo_verificacion    (str: "Huella" / "Facial" / etc.)

        Returns:
            dict: {"ok": True, "data": <respuesta>} en éxito
                  {"ok": False, "error": <str>}       en fallo
        """
        try:
            cliente = self._ObtenerCliente()
            if cliente is None:
                return {"ok": False, "error": "Supabase no configurado — guardado local en MySQL completado."}

            # 1. Mapeo y normalización estricta del payload a las columnas de Supabase
            raw_emp = asistencia_dict.get("empleado_id") if "empleado_id" in asistencia_dict else asistencia_dict.get("EmpleadoId")
            empleado_id = int(raw_emp) if raw_emp is not None else None

            raw_ts = (
                asistencia_dict.get("timestamp_marcacion")
                or asistencia_dict.get("FechaHora")
                or asistencia_dict.get("timestamp")
            )
            if isinstance(raw_ts, datetime):
                timestamp_marcacion = raw_ts.isoformat()
            elif raw_ts:
                timestamp_marcacion = str(raw_ts)
            else:
                timestamp_marcacion = datetime.now().isoformat()

            raw_tipo = asistencia_dict.get("tipo") or asistencia_dict.get("TipoEvento") or "entrada"
            tipo = str(raw_tipo).lower()

            fuente = str(asistencia_dict.get("fuente") or "manual")

            raw_verif = (
                asistencia_dict.get("tipo_verificacion")
                or asistencia_dict.get("TipoVerificacion")
                or "Manual"
            )
            tipo_verificacion = str(raw_verif)

            payload_supabase = {
                "empleado_id": empleado_id,
                "timestamp_marcacion": timestamp_marcacion,
                "tipo": tipo,
                "fuente": fuente,
                "tipo_verificacion": tipo_verificacion,
            }

            # 2. Inserción directa en la tabla 'asistencias'
            respuesta = (
                cliente.table(self.TABLA)
                .insert(payload_supabase)
                .execute()
            )

            log.info(
                f"SupabaseService: Asistencia sincronizada — "
                f"empleado_id={payload_supabase.get('empleado_id')} timestamp_marcacion={payload_supabase.get('timestamp_marcacion')}"
            )
            return {"ok": True, "data": respuesta.data}

        except Exception as e:
            # 3. Impresión clara del error en la terminal de Flask sin propagar la excepción al caller
            print(f"❌ [SupabaseService] Error al insertar asistencia en Supabase: {e}")
            traceback.print_exc()
            log.warning(
                f"SupabaseService: Sincronización fallida (best-effort, guardado local OK) — {e}"
            )
            return {"ok": False, "error": str(e)}

    def SincronizarLote(self, registros: list) -> dict:
        """
        Sincroniza una lista de registros de marcaciones (output de biometrico_service)
        con Supabase. Convierte el formato snake_case de marcaciones al CamelCase
        de la tabla Asistencias en Supabase.

        GARANTÍA: Igual que SincronizarAsistencia — nunca lanza excepción al caller.

        Args:
            registros: Lista de dicts con claves: biometrico_id, empleado_id,
                       timestamp, tipo, fuente (formato interno del sistema).

        Returns:
            dict: {"ok": True, "sincronizados": N, "fallidos": M}
                  {"ok": False, "error": <str>} si el cliente no está disponible
        """
        try:
            cliente = self._ObtenerCliente()
            if cliente is None:
                return {"ok": False, "error": "Supabase no configurado — guardado local en MySQL completado."}

            sincronizados = 0
            fallidos      = 0

            for r in registros:
                # Mapeo snake_case (interno) → CamelCase (Supabase)
                fecha_hora = r.get("timestamp")
                if isinstance(fecha_hora, datetime):
                    fecha_hora = fecha_hora.isoformat()

                payload = {
                    "EmpleadoId":   r.get("empleado_id") or r.get("biometrico_id"),
                    "BiometricoId": r.get("biometrico_id"),
                    "FechaHora":    fecha_hora,
                    "TipoEvento":   r.get("tipo", "desconocido"),
                }

                resultado = self.SincronizarAsistencia(payload)
                if resultado.get("ok"):
                    sincronizados += 1
                else:
                    fallidos += 1

            log.info(
                f"SupabaseService.SincronizarLote: "
                f"{sincronizados} sincronizados, {fallidos} fallidos de {len(registros)} registros."
            )
            return {"ok": True, "sincronizados": sincronizados, "fallidos": fallidos}

        except Exception as e:
            # ── CAPTURA TOTAL: protege el flujo principal ante cualquier error ──
            log.warning(f"SupabaseService.SincronizarLote: Error inesperado (best-effort) — {e}")
            return {"ok": False, "error": str(e)}


def replicar_asistencia_supabase(payload: dict) -> bool:
    """
    Función de conveniencia para replicar asistencia a Supabase.
    Retorna True si la replicación fue exitosa, False en caso contrario.
    """
    try:
        print(">>> ENVIANDO A SUPABASE PAYLOAD:", payload)
        resultado = SupabaseService().SincronizarAsistencia(payload)
        print(">>> RESPUESTA DE SUPABASE:", resultado)
        return bool(resultado.get("ok", False))
    except Exception as e:
        # ¡AQUÍ ESTÁ EL TRUCO! Imprimimos el error real en rojo en tu consola
        print(f"❌ ERROR REAL EN SUPABASE_SERVICE: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

