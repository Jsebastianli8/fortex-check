"""
init_db.py — Script de inicialización de base de datos y usuario admin por defecto
Ejecutar UNA SOLA VEZ después de configurar el archivo .env
"""
from app import create_app, db
from app.models.usuario import Usuario


def init():
    app = create_app()
    with app.app_context():
        # Crear todas las tablas
        db.create_all()
        print("✅ Tablas creadas correctamente.")

        # Crear usuario admin por defecto si no existe
        if not Usuario.query.filter_by(username="admin").first():
            admin = Usuario(
                username="admin",
                email="admin@fortex.local",
                rol="admin_ti",
                activo=True,
            )
            admin.set_password("Admin2024!")
            db.session.add(admin)

            rrhh = Usuario(
                username="rrhh_01",
                email="rrhh@fortex.local",
                rol="rrhh",
                activo=True,
            )
            rrhh.set_password("RRHH2024!")
            db.session.add(rrhh)

            supervisor = Usuario(
                username="supervisor_01",
                email="supervisor@fortex.local",
                rol="supervisor",
                activo=True,
            )
            supervisor.set_password("Super2024!")
            db.session.add(supervisor)

            db.session.commit()
            print("✅ Usuarios por defecto creados:")
            print("   admin / Admin2024! (admin_ti)")
            print("   rrhh_01 / RRHH2024! (rrhh)")
            print("   supervisor_01 / Super2024! (supervisor)")
            print("⚠️  CAMBIA ESTAS CONTRASEÑAS EN PRODUCCIÓN.")
        else:
            print("ℹ️  El usuario admin ya existe. No se crearon duplicados.")


if __name__ == "__main__":
    init()
