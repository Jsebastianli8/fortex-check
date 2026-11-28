# Fortex-Check — Sistema de Control de Asistencias

Sistema web profesional de gestión de asistencias con biométrico ZKTeco, auditoría completa y dashboard analítico. Construido con **Python + Flask + MySQL + Bootstrap 5**.

---

## 🏗️ Arquitectura MVC

```
fortex-check/
├── app/
│   ├── models/          # SQLAlchemy — 7 modelos con índices optimizados
│   ├── controllers/     # Flask Blueprints — 7 controladores
│   ├── services/        # Lógica de negocio desacoplada
│   ├── templates/       # Jinja2 — 12 vistas
│   └── static/          # CSS, JS, Uploads
├── init_db.py           # Inicialización de BD y usuarios por defecto
├── run.py               # Entry point
└── .env.example         # Plantilla de configuración
```

---

## ⚡ Instalación Rápida

### 1. Prerrequisitos
- Python 3.10+
- MySQL 8.x corriendo en localhost
- (Opcional) Dispositivo ZKTeco en red local

### 2. Configurar entorno

```bash
# Clonar/copiar el proyecto
cd fortex-check

# Crear entorno virtual
python -m venv venv
venv\Scripts\activate    # Windows

# Instalar dependencias
pip install -r requirements.txt
```

### 3. Configurar base de datos

```bash
# Copiar plantilla de configuración
copy .env.example .env
```

Editar `.env` con tus credenciales de MySQL:
```
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=tu_password_aqui
DB_NAME=fortex_check
```

Crear la base de datos en MySQL:
```sql
CREATE DATABASE fortex_check CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 4. Inicializar tablas y usuarios

```bash
python init_db.py
```

Esto crea todas las tablas con sus índices y los usuarios por defecto:

| Usuario       | Contraseña | Rol         |
|---------------|------------|-------------|
| admin         | Admin2024! | admin_ti    |
| rrhh_01       | RRHH2024!  | rrhh        |
| supervisor_01 | Super2024! | supervisor  |

> **⚠️ Cambiar las contraseñas por defecto antes de pasar a producción.**

### 5. Ejecutar el sistema

```bash
python run.py
```

Abrir en el navegador: **http://localhost:5000**

---

## 📊 Funcionalidades

### Dashboard
- KPIs en tiempo real: Presentes, Tardanzas, Faltas, Justificados
- Gráfico de barras semanal por estado (Chart.js)
- Heatmap de ausencias por campaña y día del mes
- Doughnut chart de distribución diaria

### Gestión de Asistencias
- Filtros avanzados: Fecha (rango), Campaña, DNI, Estado
- Paginación optimizada (50 registros por página)
- Edición con log de auditoría completo (valor_anterior → valor_nuevo)
- Carga de justificaciones PDF por asistencia

### Importación de Biométrico
- **CSV/TXT**: Drag & drop, detección automática de separador y columnas
- **TCP/IP**: Conexión directa vía `pyzk` al dispositivo ZKTeco
- Procesamiento RAM-safe en chunks de 500 registros
- Deduplicación automática de marcaciones

### Auditoría (Admin TI)
- Log de todos los eventos: LOGIN, LOGOUT, MODIFICACION, CARGA_ARCHIVO
- Diff visual JSON (valor_anterior vs valor_nuevo) en modal
- Filtros por acción, usuario y rango de fecha

---

## 🔑 Índices MySQL (Performance)

| Tabla         | Índice                        | Propósito                          |
|---------------|-------------------------------|------------------------------------|
| empleados     | `dni` (UNIQUE)                | Búsqueda rápida por DNI            |
| empleados     | `(dni, campana)`              | Filtros combinados del dashboard   |
| marcaciones   | `(empleado_id, timestamp)`    | Cruce biométrico vs horario        |
| marcaciones   | `timestamp_marcacion`         | Filtros por rango de fecha         |
| asistencias   | `(empleado_id, fecha)` (UNIQUE)| Upsert eficiente                  |
| asistencias   | `fecha`                       | KPIs del día                       |
| logs_sistema  | `timestamp`                   | Auditoría cronológica              |

---

## 📁 Formato CSV del Biométrico

```csv
ID_Empleado,Nombre,Fecha,Hora,Tipo
1234,Juan Pérez,15/04/2024,08:05:33,E
1234,Juan Pérez,15/04/2024,17:02:10,S
```

- Separador: coma `,` o punto y coma `;` (autodetectado)
- Fecha: `DD/MM/YYYY` o `YYYY-MM-DD`
- Hora: `HH:MM:SS` o `HH:MM`
- Tipo: `E`/`ENTRADA`/`IN`/`0` para entrada, `S`/`SALIDA`/`OUT`/`1` para salida

---

## 🔧 Configuración del Biométrico ZKTeco

En `.env`:
```
ZK_IP=192.168.1.201    # IP del dispositivo en la red local
ZK_PORT=4370           # Puerto estándar ZKTeco
ZK_TIMEOUT=5           # Segundos de timeout
```

---

## 🛡️ Roles y Permisos

| Función                   | admin_ti | rrhh | supervisor |
|---------------------------|:--------:|:----:|:----------:|
| Ver Dashboard             | ✅       | ✅   | ✅         |
| Ver Asistencias           | ✅       | ✅   | ✅         |
| Editar Asistencias        | ✅       | ✅   | ❌         |
| Cargar Biométrico (CSV)   | ✅       | ✅   | ❌         |
| Cargar Justificaciones    | ✅       | ✅   | ❌         |
| Ver Logs de Auditoría     | ✅       | ❌   | ❌         |
| Gestión de Empleados      | ✅       | ✅   | ❌         |

---

## 🧠 Lógica de Negocio — Cruce de Marcaciones

```
hora_entrada_real <= hora_entrada_esperada + tolerancia (10 min)
    → PRESENTE

hora_entrada_real > hora_entrada_esperada + tolerancia
    → TARDANZA (se registra minutos_retraso)

Sin marcación en el día
    → FALTA

Estado = JUSTIFICADO (manual)
    → No se sobreescribe aunque se reprocese
```

---

## Stack Técnico

| Componente  | Tecnología                          |
|-------------|-------------------------------------|
| Backend     | Python 3.10 + Flask 3.0             |
| ORM         | SQLAlchemy 3.1 + Flask-Migrate      |
| Base de datos | MySQL 8.x (PyMySQL driver)        |
| Frontend    | Bootstrap 5 + Bootstrap Icons       |
| Tablas      | DataTables.js 1.13                  |
| Gráficos    | Chart.js 4.4                        |
| Biométrico  | pyzk 0.9 (ZKTeco TCP/IP)           |
| Autenticación | Flask-Login + Werkzeug hashing   |
