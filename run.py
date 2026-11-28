"""
Fortex-Check — Entry Point
Ejecutar: python run.py
"""
import os
from app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    # Forzamos threaded=False y use_reloader=False para estabilizar los sockets de pyzk
    app.run(
        host="0.0.0.0", 
        port=port, 
        debug=os.environ.get("FLASK_DEBUG", "0") == "1", 
        threaded=False, 
        use_reloader=False
    )
