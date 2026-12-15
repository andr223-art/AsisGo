import sqlite3
import os
import psycopg2

# Configuración de PostgreSQL (ajusta tu contraseña)
PG_CONFIG = {
    'host': 'localhost',
    'port': '5432',
    'dbname': 'asisgo',
    'user': 'postgres',
    'password': 'postgres',  # ← CAMBIA ESTO
}

# Ruta al SQLite original
SQLITE_DB_PATH = os.path.join(
    os.environ.get('LOCALAPPDATA', os.path.expanduser('~')),
    'ControlAsistencia', 'asistencia.db'
)

tablas = [
    'config_general', 'turnos', 'areas', 'personal',
    'feriados_locales', 'usuarios', 'excepciones_descanso', 'reportes_procesados'
]

print("=" * 70)
print("   VERIFICACIÓN: SQLite vs PostgreSQL")
print("=" * 70)

# Conectar a SQLite
sqlite_conn = sqlite3.connect(SQLITE_DB_PATH)
sqlite_conn.row_factory = sqlite3.Row

# Conectar a PostgreSQL
pg_conn = psycopg2.connect(**PG_CONFIG)
pg_cur = pg_conn.cursor()

print(f"\n{'Tabla':<30} {'SQLite':<10} {'PostgreSQL':<12} {'Estado':<10}")
print("-" * 70)

todos_ok = True
for tabla in tablas:
    # Contar en SQLite
    try:
        cur_sqlite = sqlite_conn.execute(f"SELECT COUNT(*) FROM {tabla}")
        count_sqlite = cur_sqlite.fetchone()[0]
    except:
        count_sqlite = "N/A"
    
    # Contar en PostgreSQL
    try:
        pg_cur.execute(f"SELECT COUNT(*) FROM {tabla}")
        count_pg = pg_cur.fetchone()[0]
    except:
        count_pg = "N/A"
    
    # Comparar
    if count_sqlite == count_pg and count_sqlite != "N/A":
        estado = "✅ OK"
    else:
        estado = "❌ DIFERENTE"
        todos_ok = False
    
    print(f"{tabla:<30} {str(count_sqlite):<10} {str(count_pg):<12} {estado:<10}")

sqlite_conn.close()
pg_conn.close()

print("-" * 70)
if todos_ok:
    print("✅ TODOS LOS DATOS SE MIGRARON CORRECTAMENTE")
else:
    print("⚠️  Algunas tablas tienen conteos diferentes - revisa arriba")
print("=" * 70)
