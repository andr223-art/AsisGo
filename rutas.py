import os
import sys
import logging


def ruta_recurso(relativa):
    """Obtiene la ruta absoluta a un recurso.

    Funciona tanto en desarrollo (script .py) como cuando la app está empaquetada
    con PyInstaller (usa sys._MEIPASS si existe, si no usa la carpeta actual).
    """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relativa)


def ruta_datos(nombre_archivo):
    r"""Retorna la ruta completa en %LOCALAPPDATA%\ControlAsistencia\<nombre_archivo>.

    Crea la carpeta si no existe. Ahí viven la base de datos SQLite y el archivo de logs.
    """
    carpeta = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "ControlAsistencia")
    os.makedirs(carpeta, exist_ok=True)
    return os.path.join(carpeta, nombre_archivo)


def ruta_base_app():
    """Carpeta donde vive la aplicación.

    - Empaquetada (.exe): la carpeta del ejecutable.
    - En desarrollo: la carpeta del proyecto.
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def ruta_db():
    """Ruta de la base de datos.

    1) Modo portable (solo con el .exe): si hay asistencia.db junto al ejecutable,
       se usa esa, para que los datos viajen junto al programa.
    2) En cualquier otro caso: %LOCALAPPDATA%\\ControlAsistencia\\asistencia.db
    """
    if getattr(sys, "frozen", False):
        portable = os.path.join(ruta_base_app(), "asistencia.db")
        if os.path.exists(portable):
            return portable
    return ruta_datos("asistencia.db")


# ---------------------------------------------------------------------------
# Configuración de logging: errores.log dentro de ControlAsistencia
# ---------------------------------------------------------------------------
_log_path = ruta_datos("errores.log")
logging.basicConfig(
    filename=_log_path,
    level=logging.ERROR,
    format="%(asctime)s - %(levelname)s - %(message)s",
    encoding="utf-8",
)