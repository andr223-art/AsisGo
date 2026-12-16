# archivo: migrar_a_postgres.py
import sqlite3
import os
import sys
import hashlib
from datetime import datetime

# Intentar importar psycopg2
try:
    import psycopg2
    import psycopg2.extras
except ImportError:
    print("❌ Error: Necesitas instalar psycopg2-binary primero")
    print("   Ejecuta: pip install psycopg2-binary")
    sys.exit(1)

# ============================================================
# CONFIGURACIÓN - Cambia estos valores según tu PostgreSQL
# ============================================================
PG_CONFIG = {
    'host': 'ep-long-block-aw6ud26h-pooler.c-12.us-east-1.aws.neon.tech',
    'port': '5432',
    'dbname': 'neondb',
    'user': 'neondb_owner',
    'password': 'npg_ZCquYTnykx98',
    'sslmode': 'require',  # Neon requiere SSL
}

# Ruta a tu base de datos SQLite actual
SQLITE_DB_PATH = r'c:\Users\soluc\OneDrive\Documentos\programa1\asistencia.db'

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def crear_tablas_postgres(conn):
    """Crea las tablas en PostgreSQL si no existen."""
    with conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS config_general (
                    clave TEXT PRIMARY KEY,
                    valor TEXT NOT NULL
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS turnos (
                    id SERIAL PRIMARY KEY,
                    nombre TEXT NOT NULL,
                    detalle TEXT NOT NULL,
                    inicio TEXT NOT NULL,
                    fin TEXT NOT NULL,
                    orden INTEGER NOT NULL DEFAULT 0
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS areas (
                    nombre TEXT PRIMARY KEY,
                    base_diurna TEXT NOT NULL,
                    base_mixta TEXT NOT NULL,
                    base_nocturna TEXT NOT NULL,
                    redondeo TEXT NOT NULL,
                    redondeo_dir TEXT NOT NULL,
                    penalizacion BOOLEAN NOT NULL DEFAULT FALSE,
                    tolerancia_min INTEGER NOT NULL DEFAULT 0,
                    descuento_min INTEGER NOT NULL DEFAULT 0,
                    desc_comida_min INTEGER NOT NULL DEFAULT 0
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS personal (
                    id TEXT PRIMARY KEY,
                    nombre TEXT NOT NULL,
                    sede TEXT NOT NULL DEFAULT '',
                    area TEXT NOT NULL DEFAULT 'Sin asignar',
                    penalizacion TEXT NOT NULL DEFAULT 'heredar',
                    redondeo TEXT NOT NULL DEFAULT 'heredar',
                    dia_descanso TEXT NOT NULL DEFAULT 'Domingo',
                    desc_comida_min INTEGER NOT NULL DEFAULT 0
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS feriados_locales (
                    id SERIAL PRIMARY KEY,
                    fecha TEXT NOT NULL,
                    descripcion TEXT NOT NULL,
                    sede TEXT NOT NULL DEFAULT ''
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS usuarios (
                    usuario TEXT PRIMARY KEY,
                    password_hash TEXT NOT NULL,
                    rol TEXT NOT NULL DEFAULT 'invitado'
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS excepciones_descanso (
                    pid TEXT NOT NULL,
                    fecha TEXT NOT NULL,
                    tipo TEXT NOT NULL,
                    PRIMARY KEY (pid, fecha)
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS reportes_procesados (
                    id SERIAL PRIMARY KEY,
                    nombre_archivo TEXT NOT NULL,
                    fecha_proceso TEXT NOT NULL,
                    periodo TEXT NOT NULL,
                    total_personas INTEGER NOT NULL DEFAULT 0,
                    total_turnos INTEGER NOT NULL DEFAULT 0,
                    total_horas_normales INTEGER NOT NULL DEFAULT 0,
                    total_horas_extras INTEGER NOT NULL DEFAULT 0,
                    total_descuentos INTEGER NOT NULL DEFAULT 0,
                    total_incidencias INTEGER NOT NULL DEFAULT 0
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS audit_log (
                    id SERIAL PRIMARY KEY,
                    usuario TEXT NOT NULL,
                    accion TEXT NOT NULL,
                    detalle TEXT,
                    fecha TEXT NOT NULL,
                    ip TEXT
                );
            """)
    print("✅ Tablas creadas en PostgreSQL")

def safe_get(row, key, default=0):
    """Obtiene un valor de sqlite3.Row de forma segura (soporte para .get)."""
    try:
        return row[key]
    except (KeyError, IndexError):
        return default

def migrar_datos():
    """Migra todos los datos de SQLite a PostgreSQL."""
    
    # Verificar que existe el SQLite
    if not os.path.exists(SQLITE_DB_PATH):
        print(f"❌ No se encontró la base de datos SQLite en: {SQLITE_DB_PATH}")
        print("   Asegúrate de que AsisGo se haya ejecutado al menos una vez.")
        return False
    
    # Conectar a SQLite
    print(f"📖 Leyendo datos de SQLite: {SQLITE_DB_PATH}")
    sqlite_conn = sqlite3.connect(SQLITE_DB_PATH)
    sqlite_conn.row_factory = sqlite3.Row
    
    # Conectar a PostgreSQL
    print(f"🔗 Conectando a PostgreSQL: {PG_CONFIG['host']}:{PG_CONFIG['port']}")
    try:
        pg_conn = psycopg2.connect(**PG_CONFIG)
    except Exception as e:
        print(f"❌ No se pudo conectar a PostgreSQL: {e}")
        print("   Verifica que PostgreSQL esté instalado y ejecutándose.")
        sqlite_conn.close()
        return False
    
    crear_tablas_postgres(pg_conn)
    
    try:
        with pg_conn:
            with pg_conn.cursor() as cur:
                
                # 1. Configuración general
                print("📦 Migrando config_general...")
                rows = sqlite_conn.execute("SELECT clave, valor FROM config_general").fetchall()
                for r in rows:
                    cur.execute(
                        "INSERT INTO config_general (clave, valor) VALUES (%s, %s) ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor",
                        (r['clave'], r['valor'])
                    )
                print(f"   ✓ {len(rows)} registros")
                
                # 2. Turnos
                print("📦 Migrando turnos...")
                rows = sqlite_conn.execute("SELECT nombre, detalle, inicio, fin, orden FROM turnos ORDER BY orden").fetchall()
                for r in rows:
                    cur.execute(
                        "INSERT INTO turnos (nombre, detalle, inicio, fin, orden) VALUES (%s, %s, %s, %s, %s)",
                        (r['nombre'], r['detalle'], r['inicio'], r['fin'], r['orden'])
                    )
                print(f"   ✓ {len(rows)} registros")
                
                # 3. Áreas
                print("📦 Migrando areas...")
                rows = sqlite_conn.execute("SELECT * FROM areas").fetchall()
                for r in rows:
                    desc_comida = safe_get(r, 'desc_comida_min', 0)
                    cur.execute(
                        """INSERT INTO areas 
                           (nombre, base_diurna, base_mixta, base_nocturna, redondeo, redondeo_dir, penalizacion, tolerancia_min, descuento_min, desc_comida_min)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                           ON CONFLICT (nombre) DO UPDATE SET
                           base_diurna = EXCLUDED.base_diurna,
                           base_mixta = EXCLUDED.base_mixta,
                           base_nocturna = EXCLUDED.base_nocturna,
                           redondeo = EXCLUDED.redondeo,
                           redondeo_dir = EXCLUDED.redondeo_dir,
                           penalizacion = EXCLUDED.penalizacion,
                           tolerancia_min = EXCLUDED.tolerancia_min,
                           descuento_min = EXCLUDED.descuento_min,
                           desc_comida_min = EXCLUDED.desc_comida_min""",
                        (r['nombre'], r['base_diurna'], r['base_mixta'], r['base_nocturna'],
                         r['redondeo'], r['redondeo_dir'], bool(r['penalizacion']),
                         r['tolerancia_min'], r['descuento_min'], desc_comida)
                    )
                print(f"   ✓ {len(rows)} registros")
                
                # 4. Personal
                print("📦 Migrando personal...")
                rows = sqlite_conn.execute("SELECT * FROM personal").fetchall()
                for r in rows:
                    desc_comida = safe_get(r, 'desc_comida_min', 0)
                    cur.execute(
                        """INSERT INTO personal 
                           (id, nombre, sede, area, penalizacion, redondeo, dia_descanso, desc_comida_min)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                           ON CONFLICT (id) DO UPDATE SET
                           nombre = EXCLUDED.nombre,
                           sede = EXCLUDED.sede,
                           area = EXCLUDED.area,
                           penalizacion = EXCLUDED.penalizacion,
                           redondeo = EXCLUDED.redondeo,
                           dia_descanso = EXCLUDED.dia_descanso,
                           desc_comida_min = EXCLUDED.desc_comida_min""",
                        (r['id'], r['nombre'], r['sede'], r['area'],
                         r['penalizacion'], r['redondeo'], r['dia_descanso'],
                         desc_comida)
                    )
                print(f"   ✓ {len(rows)} registros")
                
                # 5. Feriados locales
                print("📦 Migrando feriados_locales...")
                rows = sqlite_conn.execute("SELECT * FROM feriados_locales").fetchall()
                for r in rows:
                    cur.execute(
                        "INSERT INTO feriados_locales (fecha, descripcion, sede) VALUES (%s, %s, %s)",
                        (r['fecha'], r['descripcion'], r['sede'])
                    )
                print(f"   ✓ {len(rows)} registros")
                
                # 6. Usuarios
                print("📦 Migrando usuarios...")
                rows = sqlite_conn.execute("SELECT usuario, password_hash, rol FROM usuarios").fetchall()
                for r in rows:
                    cur.execute(
                        "INSERT INTO usuarios (usuario, password_hash, rol) VALUES (%s, %s, %s) ON CONFLICT (usuario) DO UPDATE SET password_hash = EXCLUDED.password_hash, rol = EXCLUDED.rol",
                        (r['usuario'], r['password_hash'], r['rol'])
                    )
                print(f"   ✓ {len(rows)} registros")
                
                # 7. Excepciones de descanso
                print("📦 Migrando excepciones_descanso...")
                rows = sqlite_conn.execute("SELECT pid, fecha, tipo FROM excepciones_descanso").fetchall()
                for r in rows:
                    cur.execute(
                        "INSERT INTO excepciones_descanso (pid, fecha, tipo) VALUES (%s, %s, %s) ON CONFLICT (pid, fecha) DO UPDATE SET tipo = EXCLUDED.tipo",
                        (r['pid'], r['fecha'], r['tipo'])
                    )
                print(f"   ✓ {len(rows)} registros")
                
                # 8. Reportes procesados (si existen)
                print("📦 Migrando reportes_procesados...")
                try:
                    rows = sqlite_conn.execute("SELECT * FROM reportes_procesados").fetchall()
                    for r in rows:
                        cur.execute(
                            """INSERT INTO reportes_procesados 
                               (nombre_archivo, fecha_proceso, periodo, total_personas, total_turnos,
                                total_horas_normales, total_horas_extras, total_descuentos, total_incidencias)
                               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                            (r['nombre_archivo'], r['fecha_proceso'], r['periodo'],
                             r['total_personas'], r['total_turnos'], r['total_horas_normales'],
                             r['total_horas_extras'], r['total_descuentos'], r['total_incidencias'])
                        )
                    print(f"   ✓ {len(rows)} registros")
                except sqlite3.OperationalError:
                    print("   ℹ️ Tabla reportes_procesados no existe en SQLite (omitida)")
        
        print("\n✅ ¡MIGRACIÓN COMPLETADA EXITOSAMENTE!")
        print("   Todos tus datos ya están en PostgreSQL.")
        return True
        
    except Exception as e:
        print(f"❌ Error durante la migración: {e}")
        return False
    finally:
        sqlite_conn.close()
        pg_conn.close()

if __name__ == "__main__":
    print("=" * 60)
    print("   MIGRACIÓN SQLITE → POSTGRESQL (NEON) - ASISGO")
    print("=" * 60)
    print()
    print("IMPORTANTE: Asegúrate de que Neon esté activo (no en modo pausa).")
    print()
    
    if PG_CONFIG['password'] == 'TU_CONTRASEÑA_AQUÍ':
        print("❌ Primero configura tu contraseña en el archivo.")
        sys.exit(1)
    
    migrar_datos()
