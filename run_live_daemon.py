import os
import time
from datetime import datetime
from zk import ZK
from app import create_app
from app.services import procesamiento_service
from app.services.SupabaseService import SupabaseService

def run_daemon():
    app = create_app()
    
    # 1. Configuracion estricta sin quemar IPs, leyendo del entorno
    zk_ip = os.getenv('ZK_IP', '192.168.1.219')
    zk_port = int(os.getenv('ZK_PORT', 4370))
    zk_password = int(os.getenv('ZK_PASSWORD', 123))
    
    # force_udp=True para hacerlo ligero
    zk = ZK(zk_ip, port=zk_port, timeout=5, password=zk_password, force_udp=True)
    
    print(f"[{datetime.now()}] Iniciando demonio live_capture en {zk_ip}:{zk_port}...")
    
    while True:
        conn = None
        try:
            conn = zk.connect()
            print(f"[{datetime.now()}] Conectado a {zk_ip}. Escuchando eventos (live_capture)...")
            
            # Iterador bloqueante: espera eventos del biométrico
            for capture in conn.live_capture():
                if capture is None:
                    continue
                
                print(f"[{datetime.now()}] ¡Huella capturada! UserID: {capture.user_id}")
                
                # Mismo formato de diccionario usado en el sistema actual
                tipo = "entrada" if getattr(capture, "status", 0) == 0 else "salida"
                timestamp = getattr(capture, "timestamp", datetime.now())
                
                registro = {
                    "biometrico_id": int(capture.user_id),
                    "nombre":        str(capture.user_id),
                    "timestamp":     timestamp,
                    "tipo":          tipo,
                    "fuente":        "biometrico",
                }
                
                # Contexto de Flask para usar SQLAlchemy
                with app.app_context():
                    # 1. Persistencia primaria (MySQL)
                    insertados, omitidos, _ = procesamiento_service.ImportarMarcacionesDesdeLista([registro])
                    
                    if insertados > 0:
                        print(f"  -> ¡Marcación registrada en MySQL!")
                    elif omitidos > 0:
                        print(f"  -> Marcación duplicada/omitida.")
                        
                    # 2. Persistencia secundaria (Supabase)
                    SupabaseService().SincronizarLote([registro])
                    
                    # 3. Poblar tabla asistencias en tiempo real
                    try:
                        procesamiento_service.ProcesarMarcacionEnVivo(registro['biometrico_id'], registro['timestamp'])
                        print(f"  -> Asistencia procesada/actualizada.")
                    except Exception as ep:
                        print(f"  -> Error al procesar asistencia: {ep}")
                        
        except Exception as e:
            print(f"[{datetime.now()}] Error de red o en captura: {e}")
            print("Reconectando en 10 segundos...")
            time.sleep(10)
        finally:
            if conn:
                try:
                    conn.disconnect()
                except:
                    pass

if __name__ == "__main__":
    run_daemon()
