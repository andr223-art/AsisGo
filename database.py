import os
import hashlib
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()  # Carga variables desde el archivo .env

import psycopg2
import psycopg2.extras

USUARIO_ADMIN_DEFAULT = "admin"
PASSWORD_ADMIN_DEFAULT = "admin123"


def get_connection():
    """Conexión a PostgreSQL usando variables de entorno."""
    conn = psycopg2.connect(
        host=os.getenv("PG_HOST", "localhost"),
        port=os.getenv("PG_PORT", "5432"),
        dbname=os.getenv("PG_DBNAME", "asisgo"),
        user=os.getenv("PG_USER", "postgres"),
        password=os.getenv("PG_PASSWORD", ""),
        sslmode=os.getenv("PG_SSLMODE", "prefer"),
    )
    conn.autocommit = False
    return conn


def _dict_cursor(conn):
    """Devuelve un cursor que regresa filas como diccionarios."""
    return conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _crear_tablas(conn):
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
                    desc_comida_min INTEGER NOT NULL DEFAULT 0,
                    tol_entrada_min INTEGER NOT NULL DEFAULT 0,
                    tol_salida_min INTEGER NOT NULL DEFAULT 0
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
            cur.execute("""
                CREATE TABLE IF NOT EXISTS correcciones_horario (
                    id SERIAL PRIMARY KEY,
                    pid TEXT NOT NULL,
                    fecha TEXT NOT NULL,
                    entrada_corregida TEXT,
                    salida_corregida TEXT,
                    usuario TEXT NOT NULL,
                    motivo TEXT,
                    fecha_correccion TEXT NOT NULL,
                    UNIQUE (pid, fecha)
                );
            """)

# ---------------------------------------------------------------------------
# Lectura de configuración completa
# ---------------------------------------------------------------------------
def obtener_config_completa():
    conn = get_connection()
    try:
        with conn:
            cur = _dict_cursor(conn)
            cur.execute("SELECT clave, valor FROM config_general")
            filas_general = cur.fetchall()
            general = {}
            for f in filas_general:
                clave = f["clave"]
                valor = f["valor"]
                try:
                    general[clave] = int(valor)
                except ValueError:
                    general[clave] = valor

            cur.execute("SELECT nombre, detalle, inicio, fin FROM turnos ORDER BY orden")
            filas_turnos = cur.fetchall()
            general["turnos"] = [
                {"nombre": t["nombre"], "detalle": t["detalle"], "inicio": t["inicio"], "fin": t["fin"]}
                for t in filas_turnos
            ]

            cur.execute("SELECT * FROM areas")
            filas_areas = cur.fetchall()
            areas = {}
            for a in filas_areas:
                areas[a["nombre"]] = {
                    "base_diurna": a["base_diurna"],
                    "base_mixta": a["base_mixta"],
                    "base_nocturna": a["base_nocturna"],
                    "redondeo": a["redondeo"],
                    "redondeo_dir": a["redondeo_dir"],
                    "penalizacion": bool(a["penalizacion"]),
                    "tolerancia_min": int(a["tolerancia_min"]),
                    "descuento_min": int(a["descuento_min"]),
                    "desc_comida_min": int(a.get("desc_comida_min", 0) or 0),
                    "tol_entrada_min": int(a.get("tol_entrada_min", 0) or 0),
                    "tol_salida_min": int(a.get("tol_salida_min", 0) or 0),
                }

            cur.execute("SELECT * FROM personal")
            filas_personal = cur.fetchall()
            personal = {}
            for p in filas_personal:
                personal[p["id"]] = {
                    "nombre": p["nombre"],
                    "sede": p["sede"],
                    "area": p["area"],
                    "penalizacion": p["penalizacion"],
                    "redondeo": p["redondeo"],
                    "dia_descanso": p["dia_descanso"],
                    "desc_comida_min": int(p["desc_comida_min"]) if p.get("desc_comida_min") is not None else 0,
                }

            cur.execute("SELECT fecha, descripcion, sede FROM feriados_locales")
            filas_feriados = cur.fetchall()
            feriados_locales = [
                {"fecha": f["fecha"], "descripcion": f["descripcion"], "sede": f["sede"]}
                for f in filas_feriados
            ]

            cur.execute("SELECT pid, fecha, tipo FROM excepciones_descanso")
            filas_exc = cur.fetchall()
            excepciones_descanso = {}
            for row in filas_exc:
                excepciones_descanso.setdefault(row["pid"], {})[row["fecha"]] = row["tipo"]

            return {
                "general": general,
                "areas": areas,
                "personal": personal,
                "feriados_locales": feriados_locales,
                "excepciones_descanso": excepciones_descanso,
            }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# CRUD Áreas
# ---------------------------------------------------------------------------
def obtener_areas():
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        cur.execute("SELECT * FROM areas")
        return cur.fetchall()
    finally:
        conn.close()


def guardar_area(nombre, reglas):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO areas
                       (nombre, base_diurna, base_mixta, base_nocturna, redondeo, redondeo_dir, penalizacion, tolerancia_min, descuento_min, desc_comida_min, tol_entrada_min, tol_salida_min)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                       ON CONFLICT (nombre) DO UPDATE SET
                         base_diurna = EXCLUDED.base_diurna,
                         base_mixta = EXCLUDED.base_mixta,
                         base_nocturna = EXCLUDED.base_nocturna,
                         redondeo = EXCLUDED.redondeo,
                         redondeo_dir = EXCLUDED.redondeo_dir,
                         penalizacion = EXCLUDED.penalizacion,
                         tolerancia_min = EXCLUDED.tolerancia_min,
                         descuento_min = EXCLUDED.descuento_min,
                         desc_comida_min = EXCLUDED.desc_comida_min,
                         tol_entrada_min = EXCLUDED.tol_entrada_min,
                         tol_salida_min = EXCLUDED.tol_salida_min""",
                    (nombre, reglas.get("base_diurna", "08:00"), reglas.get("base_mixta", "07:00"),
                     reglas.get("base_nocturna", "06:00"), reglas.get("redondeo", "exacto"),
                     reglas.get("redondeo_dir", "cercano"), bool(reglas.get("penalizacion")),
                     int(reglas.get("tolerancia_min", 0)), int(reglas.get("descuento_min", 60)),
                     int(reglas.get("desc_comida_min", 0)),
                     int(reglas.get("tol_entrada_min", 0)), int(reglas.get("tol_salida_min", 0))),
                )
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# CRUD Personal
# ---------------------------------------------------------------------------
def obtener_personal():
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        cur.execute("SELECT * FROM personal")
        return cur.fetchall()
    finally:
        conn.close()


def guardar_persona(pid, datos_p):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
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
                    (pid, datos_p.get("nombre", ""), datos_p.get("sede", ""),
                     datos_p.get("area", "Sin asignar"), datos_p.get("penalizacion", "heredar"),
                     datos_p.get("redondeo", "heredar"), datos_p.get("dia_descanso", "Domingo"),
                     int(datos_p.get("desc_comida_min", 0))),
                )
    finally:
        conn.close()


def guardar_desc_comida(pid, minutos):
    """Guarda solo los minutos de descuento de comida de un trabajador."""
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE personal SET desc_comida_min = %s WHERE id = %s",
                    (int(minutos), pid),
                )
                if cur.rowcount == 0:
                    cur.execute(
                        """INSERT INTO personal
                           (id, nombre, sede, area, penalizacion, redondeo, dia_descanso, desc_comida_min)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                        (pid, "", "", "Sin asignar", "heredar", "heredar", "Domingo", int(minutos)),
                    )
    finally:
        conn.close()


def eliminar_persona(pid):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM personal WHERE id = %s", (pid,))
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# CRUD Feriados Locales
# ---------------------------------------------------------------------------
def obtener_feriados_locales():
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        cur.execute("SELECT * FROM feriados_locales ORDER BY fecha")
        return cur.fetchall()
    finally:
        conn.close()


def agregar_feriado_local(fecha, descripcion, sede=""):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO feriados_locales (fecha, descripcion, sede) VALUES (%s, %s, %s)",
                    (fecha, descripcion, sede),
                )
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# CRUD General y Turnos
# ---------------------------------------------------------------------------
def obtener_general():
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        cur.execute("SELECT clave, valor FROM config_general")
        filas = cur.fetchall()
        g = {}
        for f in filas:
            try:
                g[f["clave"]] = int(f["valor"])
            except ValueError:
                g[f["clave"]] = f["valor"]
        return g
    finally:
        conn.close()


def guardar_general(clave, valor):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO config_general (clave, valor) VALUES (%s, %s) "
                    "ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor",
                    (clave, str(valor)),
                )
    finally:
        conn.close()


def obtener_turnos():
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        cur.execute("SELECT * FROM turnos ORDER BY orden")
        return cur.fetchall()
    finally:
        conn.close()


def guardar_turno(nombre, detalle, inicio, fin, orden):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO turnos (nombre, detalle, inicio, fin, orden) VALUES (%s, %s, %s, %s, %s)",
                    (nombre, detalle, inicio, fin, orden),
                )
    finally:
        conn.close()


def eliminar_turno(tid):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM turnos WHERE id = %s", (tid,))
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Usuarios / Auth
# ---------------------------------------------------------------------------
def verificar_usuario(usuario, password):
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        cur.execute("SELECT password_hash, rol FROM usuarios WHERE usuario = %s", (usuario,))
        row = cur.fetchone()
        if row is None:
            return None
        if row["password_hash"] == _hash_password(password):
            return row["rol"]
        return None
    finally:
        conn.close()


def obtener_usuarios():
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        cur.execute("SELECT usuario, rol FROM usuarios ORDER BY usuario")
        return cur.fetchall()
    finally:
        conn.close()


def crear_usuario(usuario, password, rol="invitado"):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO usuarios (usuario, password_hash, rol) VALUES (%s, %s, %s) "
                    "ON CONFLICT (usuario) DO UPDATE SET password_hash = EXCLUDED.password_hash, rol = EXCLUDED.rol",
                    (usuario, _hash_password(password), rol),
                )
    finally:
        conn.close()


def eliminar_usuario(usuario):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM usuarios WHERE usuario = %s", (usuario,))
    finally:
        conn.close()


def cambiar_rol(usuario, rol):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE usuarios SET rol = %s WHERE usuario = %s", (rol, usuario))
    finally:
        conn.close()


def resetear_password(usuario, nueva_password):
    """Asigna una nueva contraseña a un usuario (hash SHA-256)."""
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE usuarios SET password_hash = %s WHERE usuario = %s",
                    (_hash_password(nueva_password), usuario),
                )
    finally:
        conn.close()


def usuario_usa_password_default(usuario):
    """Devuelve True si la contraseña del usuario sigue siendo la de fábrica (admin123)."""
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        cur.execute(
            "SELECT password_hash FROM usuarios WHERE usuario = %s", (usuario,)
        )
        row = cur.fetchone()
        if row is None:
            return False
        return row["password_hash"] == _hash_password(PASSWORD_ADMIN_DEFAULT)
    finally:
        conn.close()


def cambiar_nombre_usuario(usuario_viejo, usuario_nuevo):
    """Cambia el nombre de usuario (clave primaria)."""
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE usuarios SET usuario = %s WHERE usuario = %s",
                    (usuario_nuevo, usuario_viejo),
                )
    finally:
        conn.close()


def eliminar_feriado_local(fid):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM feriados_locales WHERE id = %s", (fid,))
    finally:
        conn.close()


def eliminar_area(nombre):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM areas WHERE nombre = %s", (nombre,))
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Guardar configuración completa (sobrescribe todas las tablas desde cfg)
# ---------------------------------------------------------------------------
def guardar_config_completa(cfg):
    """Guarda toda la configuración en PostgreSQL, sobrescribiendo las tablas."""
    from datetime import datetime

    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                # Agregar columna desc_comida_min a personal si no existe (PostgreSQL)
                try:
                    cur.execute("""
                        ALTER TABLE personal ADD COLUMN desc_comida_min INTEGER NOT NULL DEFAULT 0
                    """)
                except psycopg2.errors.DuplicateColumn:
                    conn.rollback()
                    pass  # Ya existe

                cur.execute("DELETE FROM config_general")
                cur.execute("DELETE FROM turnos")
                cur.execute("DELETE FROM areas")
                cur.execute("DELETE FROM personal")
                cur.execute("DELETE FROM feriados_locales")
                cur.execute("DELETE FROM excepciones_descanso")

                general = cfg.get("general", {})
                for clave, valor in general.items():
                    if clave == "turnos":
                        continue
                    cur.execute(
                        "INSERT INTO config_general (clave, valor) VALUES (%s, %s)",
                        (clave, str(valor)),
                    )

                for i, t in enumerate(general.get("turnos", [])):
                    cur.execute(
                        "INSERT INTO turnos (nombre, detalle, inicio, fin, orden) VALUES (%s, %s, %s, %s, %s)",
                        (t.get("nombre", ""), t.get("detalle", ""), t.get("inicio", ""), t.get("fin", ""), i),
                    )

                for nombre, reglas in cfg.get("areas", {}).items():
                    cur.execute(
                        """INSERT INTO areas
                           (nombre, base_diurna, base_mixta, base_nocturna, redondeo, redondeo_dir, penalizacion, tolerancia_min, descuento_min, desc_comida_min, tol_entrada_min, tol_salida_min)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                        (nombre, reglas.get("base_diurna", "08:00"), reglas.get("base_mixta", "07:00"),
                         reglas.get("base_nocturna", "06:00"), reglas.get("redondeo", "exacto"),
                         reglas.get("redondeo_dir", "cercano"), bool(reglas.get("penalizacion")),
                         int(reglas.get("tolerancia_min", 0)), int(reglas.get("descuento_min", 60)),
                         int(reglas.get("desc_comida_min", 0)),
                         int(reglas.get("tol_entrada_min", 0)), int(reglas.get("tol_salida_min", 0))),
                    )

                for pid, p in cfg.get("personal", {}).items():
                    cur.execute(
                        """INSERT INTO personal
                           (id, nombre, sede, area, penalizacion, redondeo, dia_descanso, desc_comida_min)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                        (pid, p.get("nombre", ""), p.get("sede", ""), p.get("area", "Sin asignar"),
                         p.get("penalizacion", "heredar"), p.get("redondeo", "heredar"),
                         p.get("dia_descanso", "Domingo"), int(p.get("desc_comida_min", 0))),
                    )

                for fl in cfg.get("feriados_locales", []):
                    cur.execute(
                        "INSERT INTO feriados_locales (fecha, descripcion, sede) VALUES (%s, %s, %s)",
                        (fl.get("fecha", ""), fl.get("descripcion", ""), fl.get("sede", "")),
                    )

                for pid, fechas in cfg.get("excepciones_descanso", {}).items():
                    for fecha, tipo in fechas.items():
                        cur.execute(
                            "INSERT INTO excepciones_descanso (pid, fecha, tipo) VALUES (%s, %s, %s)",
                            (pid, fecha, tipo),
                        )
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _insertar_admin_por_defecto(conn):
    with conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM usuarios")
            existente = cur.fetchone()[0]
            if existente == 0:
                cur.execute(
                    "INSERT INTO usuarios (usuario, password_hash, rol) VALUES (%s, %s, %s)",
                    (USUARIO_ADMIN_DEFAULT, _hash_password(PASSWORD_ADMIN_DEFAULT), "admin"),
                )


def inicializar_db():
    conn = get_connection()
    try:
        _crear_tablas(conn)
        _insertar_admin_por_defecto(conn)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# HISTORIAL DE REPORTES PROCESADOS
# ---------------------------------------------------------------------------
def guardar_reporte_procesado(nombre_archivo, periodo, estadisticas):
    """Guarda un registro del reporte procesado en el historial."""
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO reportes_procesados
                       (nombre_archivo, fecha_proceso, periodo,
                        total_personas, total_turnos, total_horas_normales,
                        total_horas_extras, total_descuentos, total_incidencias)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    (
                        nombre_archivo,
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        periodo,
                        int(estadisticas.get("total_personas", 0)),
                        int(estadisticas.get("total_turnos", 0)),
                        int(estadisticas.get("total_horas_normales", 0)),
                        int(estadisticas.get("total_horas_extras", 0)),
                        int(estadisticas.get("total_descuentos", 0)),
                        int(estadisticas.get("total_incidencias", 0)),
                    ),
                )
    finally:
        conn.close()


def obtener_historial_reportes(limite=50):
    """Devuelve la lista de reportes procesados (más recientes primero)."""
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        cur.execute(
            """SELECT id, nombre_archivo, fecha_proceso, periodo,
                      total_personas, total_turnos, total_horas_normales,
                      total_horas_extras, total_descuentos, total_incidencias
               FROM reportes_procesados
               ORDER BY fecha_proceso DESC
               LIMIT %s""",
            (limite,),
        )
        return cur.fetchall()
    finally:
        conn.close()


def eliminar_reporte_historial(reporte_id):
    """Elimina un registro del historial de reportes."""
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM reportes_procesados WHERE id = %s", (reporte_id,))
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# AUDITORÍA / HISTORIAL DE MOVIMIENTOS
# ---------------------------------------------------------------------------
def registrar_movimiento(usuario: str, accion: str, detalle: str = None, ip: str = None):
    """Registra una acción de usuario en el log de auditoría."""
    from datetime import datetime
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO audit_log (usuario, accion, detalle, fecha, ip)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (usuario, accion, detalle, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), ip),
                )
    finally:
        conn.close()


def obtener_audit_log(limite: int = 100):
    """Devuelve el historial de movimientos (más recientes primero)."""
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        cur.execute(
            """SELECT id, usuario, accion, detalle, fecha, ip
               FROM audit_log
               ORDER BY fecha DESC
               LIMIT %s""",
            (limite,),
        )
        return cur.fetchall()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# TOLERANCIA DE ENTRADA Y SALIDA
# ---------------------------------------------------------------------------
def obtener_tolerancia():
    """Obtiene los minutos de tolerancia de entrada y salida desde config_general.

    Devuelve un dict: {"entrada": int, "salida": int}
    Valores por defecto: 15 min cada uno.
    """
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        cur.execute("SELECT clave, valor FROM config_general WHERE clave IN (%s, %s)", ("tolerancia_entrada_min", "tolerancia_salida_min"))
        filas = {f["clave"]: f["valor"] for f in cur.fetchall()}
        return {
            "entrada": int(filas.get("tolerancia_entrada_min", 15) or 15),
            "salida": int(filas.get("tolerancia_salida_min", 15) or 15),
        }
    finally:
        conn.close()


def guardar_tolerancia(entrada_min: int, salida_min: int):
    """Guarda los minutos de tolerancia en config_general."""
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO config_general (clave, valor) VALUES (%s, %s) "
                    "ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor",
                    ("tolerancia_entrada_min", str(int(entrada_min))),
                )
                cur.execute(
                    "INSERT INTO config_general (clave, valor) VALUES (%s, %s) "
                    "ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor",
                    ("tolerancia_salida_min", str(int(salida_min))),
                )
    finally:
        conn.close()



# ---------------------------------------------------------------------------
# CORRECCIONES MANUALES DE HORARIO
# ---------------------------------------------------------------------------
def guardar_correccion_horario(pid: str, fecha, entrada_corregida=None, salida_corregida=None,
                                usuario: str = "", motivo: str = None):
    """Guarda o actualiza una corrección manual de horario para un trabajador en una fecha."""
    from datetime import datetime
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                fecha_str = fecha.isoformat() if hasattr(fecha, "isoformat") else str(fecha)
                ent_str = entrada_corregida.strftime("%H:%M") if entrada_corregida else None
                sal_str = salida_corregida.strftime("%H:%M") if salida_corregida else None
                cur.execute("""
                    INSERT INTO correcciones_horario
                        (pid, fecha, entrada_corregida, salida_corregida, usuario, motivo, fecha_correccion)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (pid, fecha) DO UPDATE SET
                        entrada_corregida = EXCLUDED.entrada_corregida,
                        salida_corregida = EXCLUDED.salida_corregida,
                        usuario = EXCLUDED.usuario,
                        motivo = EXCLUDED.motivo,
                        fecha_correccion = EXCLUDED.fecha_correccion
                """, (
                    pid, fecha_str, ent_str, sal_str, usuario, motivo,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                ))
    finally:
        conn.close()


def obtener_correcciones_horario(limite: int = 100):
    """Devuelve todas las correcciones de horario (más recientes primero)."""
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        cur.execute("""
            SELECT id, pid, fecha, entrada_corregida, salida_corregida, usuario, motivo, fecha_correccion
            FROM correcciones_horario
            ORDER BY fecha_correccion DESC
            LIMIT %s
        """, (limite,))
        return cur.fetchall()
    finally:
        conn.close()


def obtener_correccion_horario(pid: str, fecha):
    """Devuelve la corrección de horario para un trabajador en una fecha específica, o None."""
    conn = get_connection()
    try:
        cur = _dict_cursor(conn)
        fecha_str = fecha.isoformat() if hasattr(fecha, "isoformat") else str(fecha)
        cur.execute("""
            SELECT id, pid, fecha, entrada_corregida, salida_corregida, usuario, motivo, fecha_correccion
            FROM correcciones_horario
            WHERE pid = %s AND fecha = %s
        """, (pid, fecha_str))
        return cur.fetchone()
    finally:
        conn.close()


def eliminar_correccion_horario(correccion_id: int):
    """Elimina una corrección de horario por su ID."""
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM correcciones_horario WHERE id = %s", (correccion_id,))
    finally:
        conn.close()
