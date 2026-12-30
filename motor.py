# -*- coding: utf-8 -*-
"""
MOTOR DE CÁLCULO - Procesador de asistencia ZKBio Zlink (Guatemala)

No depende de ninguna interfaz: lo usa app.py (Streamlit) pero también se
puede importar desde otro script. Solo requiere openpyxl.
"""

import copy
import csv
import io
import os
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, date, time, timedelta

from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule

from database import obtener_tolerancia
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

SIN_AREA = "Sin asignar"
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
DIAS_DESCANSO = ["Domingo", "Sábado", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Rotativo"]

# ----------------------------------------------------------------------------
# CONFIGURACIÁâN POR DEFECTO
# ----------------------------------------------------------------------------
REGLAS_AREA_DEFECTO = {
    "base_diurna": "08:00",     # horas normales de la jornada Diurna
    "base_mixta": "07:00",
    "base_nocturna": "06:00",
    "redondeo": "exacto",       # exacto | media_hora | hora
    "redondeo_dir": "cercano",  # cercano | abajo
    "penalizacion": False,      # descontar por llegar tarde
    "tolerancia_min": 0,        # minutos de gracia (0 = cualquier minuto tarde)
    "descuento_min": 60,        # minutos que se descuentan por tardanza
    "tol_entrada_min": 0,       # min tolerados ANTES del inicio del turno (se normaliza a la hora oficial)
    "tol_salida_min": 0,        # min tolerados DESPUÁâ°S del fin del turno (se normaliza a la hora de fin)
}

CONFIG_DEFECTO = {
    "general": {
        "margen_antes": 20,
        "margen_despues": 39,
        "max_horas_turno": 14,
        "minutos_duplicada": 5,
        # Horarios OFICIALES (la ventana real = inicio-margen_antes ... fin+margen_despues)
        "turnos": [
            {"nombre": "Mixta", "detalle": "Mixta madrugada", "inicio": "04:00", "fin": "04:00"},
            {"nombre": "Diurna", "detalle": "Diurna", "inicio": "05:00", "fin": "09:00"},
            {"nombre": "Mixta", "detalle": "Mixta tarde", "inicio": "10:00", "fin": "17:00"},
            {"nombre": "Nocturna", "detalle": "Nocturna", "inicio": "18:00", "fin": "03:00"},
        ],
    },
    "areas": {
        SIN_AREA: dict(REGLAS_AREA_DEFECTO),
        "Descarga": dict(REGLAS_AREA_DEFECTO),
        "Lavado de bandeja": dict(REGLAS_AREA_DEFECTO),
        "Picking": dict(REGLAS_AREA_DEFECTO),
    },
    # id -> {"nombre","sede","area","penalizacion","redondeo","dia_descanso"}
    "personal": {},
    # Lista de feriados locales o excepciones [{"fecha": "YYYY-MM-DD", "descripcion": "...", "sede": "..."}]
    "feriados_locales": [],
}

ETQ_REDONDEO = {"exacto": "Minutaje exacto", "media_hora": "Bloques de media hora",
                "hora": "Horas completas"}
ETQ_PENAL = {"heredar": "Heredar", "si": "Sí", "no": "No"}
ETQ_RED_PERSONA = {"heredar": "Heredar", "exacto": "Exacto",
                   "media_hora": "Media hora", "hora": "Hora completa"}


def _inv(d):
    return {v: k for k, v in d.items()}


# ----------------------------------------------------------------------------
# UTILIDADES
# ----------------------------------------------------------------------------
def hhmm_a_min(s):
    """'07:20' -> 440. Devuelve None si no es válido."""
    try:
        h, m = str(s).strip().split(":")[:2]
        h, m = int(h), int(m)
        if 0 <= h <= 99 and 0 <= m < 60:
            return h * 60 + m
    except Exception:
        pass
    return None


def _mm(valor):
    """Convierte 'HH:MM' a minutos, devolviendo 0 si está vacío o es inválido."""
    v = hhmm_a_min(valor)
    return v if v is not None else 0


def minutos_de(valor):
    """Versión pública de _mm: 'HH:MM' -> minutos (0 si está vacío o es inválido).

    Pensada para uso desde app.py o scripts externos.
    """
    return _mm(valor)


def min_a_hhmm(m):
    m = int(round(m))
    return f"{m // 60:02d}:{m % 60:02d}"


def _norm(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode()
    return s.strip().lower()


def calcular_pascua(anio):
    """Calcula la fecha del Domingo de Pascua (algoritmo de Gauss / Meeus-Jones-Butcher)."""
    a = anio % 19
    b = anio // 100
    c = anio % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return date(anio, mes, dia)


def obtener_festivos_guatemala(anio):
    """
    Devuelve un diccionario {date: {"descripcion": str, "tipo": "completo"|"medio_dia"}}
    con los asuetos oficiales de Guatemala (Art. 127 Código de Trabajo) y medio día (24 y 31 dic).
    """
    festivos = {
        date(anio, 1, 1): {"descripcion": "Año Nuevo", "tipo": "completo"},
        date(anio, 5, 1): {"descripcion": "Día del Trabajo", "tipo": "completo"},
        date(anio, 6, 30): {"descripcion": "Día del Ejército", "tipo": "completo"},
        date(anio, 9, 15): {"descripcion": "Día de la Independencia", "tipo": "completo"},
        date(anio, 10, 20): {"descripcion": "Día de la Revolución", "tipo": "completo"},
        date(anio, 11, 1): {"descripcion": "Día de Todos los Santos", "tipo": "completo"},
        date(anio, 12, 24): {"descripcion": "Nochebuena (Medio día)", "tipo": "medio_dia"},
        date(anio, 12, 25): {"descripcion": "Navidad", "tipo": "completo"},
        date(anio, 12, 31): {"descripcion": "Fin de Año (Medio día)", "tipo": "medio_dia"},
    }
    # Semana Santa (móviles)
    pascua = calcular_pascua(anio)
    jueves_santo = pascua - timedelta(days=3)
    viernes_santo = pascua - timedelta(days=2)
    sabado_santo = pascua - timedelta(days=1)
    
    festivos[jueves_santo] = {"descripcion": "Jueves Santo", "tipo": "completo"}
    festivos[viernes_santo] = {"descripcion": "Viernes Santo", "tipo": "completo"}
    festivos[sabado_santo] = {"descripcion": "Sábado Santo", "tipo": "completo"}
    return festivos


def completar_config(cfg):
    """Rellena con valores por defecto lo que falte (por si la config es antigua)."""
    base = copy.deepcopy(CONFIG_DEFECTO)
    cfg = cfg or {}
    gen = dict(base["general"])
    gen.update({k: v for k, v in cfg.get("general", {}).items() if k != "turnos"})
    turnos = cfg.get("general", {}).get("turnos") or base["general"]["turnos"]
    gen["turnos"] = turnos
    areas = {}
    for nombre, reglas in (cfg.get("areas") or base["areas"]).items():
        r = dict(REGLAS_AREA_DEFECTO)
        r.update(reglas or {})
        areas[nombre] = r
    if SIN_AREA not in areas:
        areas = {SIN_AREA: dict(REGLAS_AREA_DEFECTO), **areas}
    feriados_locales = cfg.get("feriados_locales", base["feriados_locales"])
    return {
        "general": gen,
        "areas": areas,
        "personal": dict(cfg.get("personal") or {}),
        "feriados_locales": feriados_locales,
        "excepciones_descanso": cfg.get("excepciones_descanso", {}),
    }


# ----------------------------------------------------------------------------
# LECTURA DEL ARCHIVO DE ZLINK
# ----------------------------------------------------------------------------
def _a_time(v):
    if isinstance(v, datetime):
        return v.time()
    if isinstance(v, time):
        return v
    if isinstance(v, str) and v.strip():
        for fmt in ("%H:%M:%S", "%H:%M"):
            try:
                return datetime.strptime(v.strip(), fmt).time()
            except ValueError:
                pass
    return None


def _a_fecha(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, str) and v.strip():
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(v.strip()[:10], fmt).date()
            except ValueError:
                pass
    return None


def _buscar_columna(enc_norm, palabras_clave):
    """Busca una columna cuyo encabezado normalizado contenga todas las palabras clave."""
    for nombre_norm, idx_orig in enc_norm.items():
        if all(pk in nombre_norm for pk in palabras_clave):
            return idx_orig
    return None


def leer_zlink(fuente):
    """
    Lee el reporte 'Primero y Último' de Zlink.
    `fuente` puede ser una ruta, bytes o un archivo subido.
    Devuelve lista de dicts: id, nombre, sede, fecha, primera, ultima.
    """
    if isinstance(fuente, (bytes, bytearray)):
        fuente = io.BytesIO(fuente)
    wb = load_workbook(fuente, data_only=True, read_only=True)
    ws = wb.active
    filas = list(ws.iter_rows(values_only=True))
    wb.close()

    # Encontrar la fila de encabezados (buscar una celda que contenga 'id' y 'persona')
    idx = None
    for i, f in enumerate(filas[:20]):
        if not f:
            continue
        for c in f:
            if isinstance(c, str) and "id" in c.strip().lower() and "persona" in c.strip().lower():
                idx = i
                break
        if idx is not None:
            break

    if idx is None:
        raise ValueError("No se encontró la fila de encabezados. "
                         "¿Es el reporte 'Primero y Último' de Zlink?")

    # Mapear encabezados normalizados -> índice original
    enc_norm = {}
    for j, c in enumerate(filas[idx]):
        if c is not None:
            enc_norm[_norm(str(c)).strip()] = j

    # Buscar columnas por palabras clave (tolerante a encoding y tildes)
    id_col = _buscar_columna(enc_norm, ["id", "persona"])
    nom_col = _buscar_columna(enc_norm, ["nombre", "persona"])
    fecha_col = _buscar_columna(enc_norm, ["fecha"])
    primera_col = _buscar_columna(enc_norm, ["primera", "perfor"])
    ultima_col = _buscar_columna(enc_norm, ["ultima", "perfor"])
    depto_col = _buscar_columna(enc_norm, ["departamento"])

    faltan = []
    if id_col is None:
        faltan.append("ID de persona")
    if nom_col is None:
        faltan.append("Nombre de la persona")
    if fecha_col is None:
        faltan.append("Fecha")
    if primera_col is None:
        faltan.append("Primera perforación")
    if ultima_col is None:
        faltan.append("Última perforación")
    if faltan:
        raise ValueError("Faltan columnas en el archivo: " + ", ".join(faltan))

    regs = []
    for f in filas[idx + 1:]:
        if not f or f[id_col] in (None, ""):
            continue
        fecha = _a_fecha(f[fecha_col])
        if fecha is None:
            continue
        sede = ""
        if depto_col is not None and f[depto_col] is not None:
            sede = str(f[depto_col]).strip()
        regs.append({
            "id": str(f[id_col]).strip(),
            "nombre": str(f[nom_col] or "").strip(),
            "sede": sede,
            "fecha": fecha,
            "primera": _a_time(f[primera_col]),
            "ultima": _a_time(f[ultima_col]),
        })
    return regs


def personas_de(registros):
    """id -> {nombre, sede} a partir de los registros leídos."""
    p = {}
    for r in registros:
        p.setdefault(r["id"], {"nombre": r["nombre"], "sede": r["sede"]})
    return p


# ----------------------------------------------------------------------------
# DETECCIÁâN DE JORNADA
# ----------------------------------------------------------------------------
def _dif_firmada(m, ref):
    """Diferencia m - ref en minutos, en el rango (-720, 720]."""
    d = (m - ref) % 1440
    return d - 1440 if d > 720 else d


def detectar_jornada(entrada_min, cfg):
    """
    Según la hora de ENTRADA (minutos desde 00:00) devuelve:
        (nombre_jornada, detalle, hora_oficial_min, minutos_tarde, fuera_de_rango)
    La hora oficial es la hora en punto cuya ventana [-antes, +despues] contiene la entrada.
    """
    g = cfg["general"]
    antes, despues = int(g["margen_antes"]), int(g["margen_despues"])
    mejor = None
    for t in g["turnos"]:
        ini, fin = hhmm_a_min(t["inicio"]), hhmm_a_min(t["fin"])
        if ini is None or fin is None:
            continue
        span = (fin - ini) % 1440
        for k in range(0, span + 1, 60):
            ref = (ini + k) % 1440
            d = _dif_firmada(entrada_min, ref)
            if -antes <= d <= despues:
                return t["nombre"], t.get("detalle", t["nombre"]), ref, max(0, d), False
            if mejor is None or abs(d) < mejor[0]:
                mejor = (abs(d), t, ref, d)
    if mejor is None:
        return "Mixta", "Mixta", entrada_min, 0, True
    _, t, ref, d = mejor
    return t["nombre"], t.get("detalle", t["nombre"]), ref, max(0, d), True


# ----------------------------------------------------------------------------
# REGLAS EFECTIVAS Y CÁLCULO DE HORAS
# ----------------------------------------------------------------------------
def reglas_efectivas(cfg, pid):
    p = cfg["personal"].get(pid, {})
    area = p.get("area") or SIN_AREA
    if area not in cfg["areas"]:
        area = SIN_AREA
    r = dict(cfg["areas"][area])
    pen = p.get("penalizacion", "heredar")
    if pen == "si":
        r["penalizacion"] = True
    elif pen == "no":
        r["penalizacion"] = False
    red = p.get("redondeo", "heredar")
    if red in ("exacto", "media_hora", "hora"):
        r["redondeo"] = red
    r["desc_comida_min"] = int(p.get("desc_comida_min", 0))
    r["area"] = area
    return r


def redondear(minutos, modo, direccion=None):
    if modo == "exacto":
        return minutos

    horas = minutos // 60
    minutos_excedentes = minutos % 60

    if modo == "hora":
        # Bloques de hora completa
        if direccion == "abajo":
            return horas * 60
        # cercano: 30 min o más sube a la hora siguiente
        return (horas + 1) * 60 if minutos_excedentes >= 30 else horas * 60

    # modo == "media_hora"
    if direccion == "abajo":
        # Siempre hacia abajo al bloque de media hora anterior
        if minutos_excedentes < 30:
            return horas * 60
        return horas * 60 + 30

    # modo == "media_hora" con direccion == "cercano"
    if minutos_excedentes <= 19:
        return horas * 60
    elif minutos_excedentes <= 39:
        return horas * 60 + 30
    else:
        return (horas + 1) * 60


def _dist_circ(a, b):
    d = abs(a - b) % 1440
    return min(d, 1440 - d)


def _clasificar_huerfana(m, ent_min, sal_min):
    if not ent_min and not sal_min:
        return "Indeterminada"
    de = min((_dist_circ(m, x) for x in ent_min), default=9999)
    ds = min((_dist_circ(m, x) for x in sal_min), default=9999)
    if min(de, ds) > 180:
        return "Indeterminada"
    return "Solo entrada (probable)" if de <= ds else "Solo salida (probable)"


NOMBRES_DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


def clasificar_dia(d_fecha, pid, cfg, sede, fechas_trabajadas=None):
    """
    Devuelve (tipo_dia, descripcion)
    tipo_dia: 'asueto', 'feriado', 'asueto_medio_dia', 'descanso', 'laboral'
    """
    festivos = obtener_festivos_guatemala(d_fecha.year)

    # --- Excepciones de descanso por fecha (sobreescriben todo, incluso festivos) ---
    exc = cfg.get("excepciones_descanso", {})
    exc_pid = exc.get(pid, {})
    fecha_str = d_fecha.isoformat()
    if fecha_str in exc_pid:
        exc_tipo = exc_pid[fecha_str]
        if exc_tipo == "laboral":
            return "laboral", "Día Laboral (Excepción forzada)"
        elif exc_tipo == "descanso":
            return "descanso", "Descanso (Excepción forzada)"

    if d_fecha in festivos:
        info_f = festivos[d_fecha]
        if info_f["tipo"] == "medio_dia":
            return "asueto_medio_dia", info_f["descripcion"]
        return "asueto", info_f["descripcion"]

    for fl in cfg.get("feriados_locales", []):
        try:
            f_date = datetime.strptime(fl["fecha"], "%Y-%m-%d").date()
            if f_date == d_fecha:
                s_l = fl.get("sede", "").strip()
                if not s_l or s_l.lower() == sede.lower():
                    return "feriado", fl.get("descripcion", "Feriado Local")
        except Exception:
            pass

    p_cfg = cfg["personal"].get(pid, {})
    dia_desc = p_cfg.get("dia_descanso", "Domingo")
    nombre_dia_actual = NOMBRES_DIAS[d_fecha.weekday()]

    if dia_desc != "Rotativo" and dia_desc == nombre_dia_actual:
        # Validar si el trabajador completó TODOS los días hábiles de la semana (si faltó a 1, no aplica descanso extra especial)
        if fechas_trabajadas is not None:
            inicio_sem = d_fecha - timedelta(days=d_fecha.weekday())
            dias_en_sem = [inicio_sem + timedelta(days=i) for i in range(7)]
            dias_previos_habiles = [fd for fd in dias_en_sem if fd != d_fecha and fd <= d_fecha]
            if dias_previos_habiles and fechas_trabajadas:
                min_trab = min(fechas_trabajadas)
                max_trab = max(fechas_trabajadas)
                dias_activos_esperados = [fd for fd in dias_previos_habiles if min_trab <= fd <= max_trab]
                if dias_activos_esperados:
                    trabajó_todos = all(dh in fechas_trabajadas for dh in dias_activos_esperados)
                    if not trabajó_todos:
                        return "laboral", "Día Laboral (Faltó en la semana, no cumple semana completa)"

        return "descanso", f"Descanso ({dia_desc})"

    return "laboral", "Día Laboral"



def calcular(registros, cfg, correcciones=None):
    """
    Une las marcaciones de cada trabajador y calcula turnos.
    Devuelve dict con: turnos, incidencias, personas, periodo, orden_areas
    `correcciones`: dict {(pid, fecha_str): {"entrada": time, "salida": time}} con correcciones manuales.
    """
    cfg = completar_config(cfg)
    correcciones = correcciones or {}
    g = cfg["general"]
    limite = timedelta(hours=float(g["max_horas_turno"]))
    dup = timedelta(minutes=int(g["minutos_duplicada"]))

    info = personas_de(registros)
    marcas = defaultdict(list)
    for r in registros:
        for t in (r["primera"], r["ultima"]):
            if t is not None:
                marcas[r["id"]].append(datetime.combine(r["fecha"], t))

    fechas = [r["fecha"] for r in registros]
    ultima_fecha = max(fechas) if fechas else None
    primera_fecha = min(fechas) if fechas else None

    turnos, incidencias = [], []
    for pid, lista in marcas.items():
        nombre, sede = info[pid]["nombre"], info[pid]["sede"]
        reglas = reglas_efectivas(cfg, pid)
        area = reglas["area"]

        lista = sorted(set(lista))
        limpias = []
        for m in lista:
            if not limpias or (m - limpias[-1]) > dup:
                limpias.append(m)

        # --- emparejar entrada -> salida
        pares, sueltas = [], []
        i = 0
        while i < len(limpias):
            ent = limpias[i]
            # Si hay una siguiente marcación, probamos si es salida
            if i + 1 < len(limpias):
                sal = limpias[i + 1]
                # Si la salida es antes que la entrada, es al día siguiente
                if sal < ent:
                    sal += timedelta(days=1)
                
                if (sal - ent) <= limite:
                    pares.append((ent, sal))
                    i += 2
                    continue
            sueltas.append((i, ent))
            i += 1

        # --- turnos calculados
        fechas_trabajadas = {ent.date() for ent, sal in pares}
        for ent, sal in pares:
            d_fecha = ent.date()
            # --- Aplicar corrección manual de horario si existe ---
            clave_corr = (pid, d_fecha.isoformat())
            if clave_corr in correcciones:
                corr = correcciones[clave_corr]
                if corr.get("entrada"):
                    ent = datetime.combine(d_fecha, corr["entrada"])
                if corr.get("salida"):
                    sal = datetime.combine(d_fecha, corr["salida"])
                    if sal < ent:
                        sal += timedelta(days=1)
            tipo_dia, desc_dia = clasificar_dia(d_fecha, pid, cfg, sede, fechas_trabajadas)

            e_min_real = ent.hour * 60 + ent.minute
            nombre_j, detalle_j, ref, tarde, fuera = detectar_jornada(e_min_real, cfg)
            base_val = hhmm_a_min(reglas.get("base_" + nombre_j.lower(), "08:00"))
            base = base_val if base_val and base_val > 0 else 480  # 08:00 por defecto si está mal o vacío

            # --- Tolerancia de entrada por área ---
            tol_entrada_area = int(reglas.get("tol_entrada_min", 0))
            e_min_efectivo = e_min_real
            if ref is not None and tol_entrada_area > 0:
                if e_min_real <= ref:
                    # Entró temprano o exactamente a la hora oficial
                    diff_antes = ref - e_min_real
                    if 0 < diff_antes <= tol_entrada_area:
                        e_min_efectivo = ref
                        tarde = 0  # dentro de tolerancia, no cuenta como tarde ni descuento
                else:
                    # Entró tarde después de la hora oficial
                    diff_despues = e_min_real - ref
                    if 0 < diff_despues <= tol_entrada_area:
                        # Se normaliza a la siguiente hora oficial (ref + 60 min)
                        e_min_efectivo = ref + 60
                        tarde = 0  # dentro de tolerancia, no cuenta como tarde ni descuento

            # --- Fin oficial del turno (hora oficial + duración base del turno) ---
            fin_turno_min = ref + base if ref is not None else e_min_real + base

            # --- Minutos de salida (ajustar si es al día siguiente) ---
            s_min_real = sal.hour * 60 + sal.minute
            if sal.date() > ent.date():
                s_min_real += 1440  # salió al día siguiente

            # --- Tolerancia de salida por área ---
            # Si salió dentro de los X minutos DESPUÁâ°S del fin del turno, se normaliza a la hora de fin
            tol_salida_area = int(reglas.get("tol_salida_min", 0))
            s_min_efectivo = s_min_real
            if tol_salida_area > 0 and s_min_real >= fin_turno_min:
                diff_despues = s_min_real - fin_turno_min
                if 0 <= diff_despues <= tol_salida_area:
                    s_min_efectivo = fin_turno_min

            total_real = s_min_efectivo - e_min_efectivo
            # Descuento de comida (si el área lo tiene configurado)
            desc_comida = int(reglas.get("desc_comida_min", 0))
            notas = []
            if desc_comida > 0 and total_real > 0:
                # Nunca descontar más de lo trabajado
                desc_comida_aplicado = min(desc_comida, total_real)
                total_real -= desc_comida_aplicado
                notas.append(f"Descuento comida {desc_comida_aplicado} min")
            contado = redondear(total_real, reglas["redondeo"], reglas["redondeo_dir"])

            normales = 0
            extras = 0
            extras_especiales = 0
            tipo_extra_str = ""

            if reglas["redondeo"] != "exacto" and contado != total_real:
                notas.append(f"Redondeo {min_a_hhmm(total_real)}→{min_a_hhmm(contado)}")

            if tipo_dia in ("asueto", "feriado"):
                # En asueto nocturno la jornada máxima normal es de 6h; el resto son extras de asueto
                if nombre_j == "Nocturna":
                    normales = min(contado, 360)
                    extras_especiales = max(0, contado - 360)
                    tipo_extra_str = f"Extra Especial ({desc_dia})" if extras_especiales > 0 else ""
                    if extras_especiales > 0:
                        notas.append(f"Extras de asueto nocturno: {min_a_hhmm(extras_especiales)}")
                    if normales > 0:
                        notas.append(f"Asueto trabajado: {min_a_hhmm(normales)}")
                else:
                    # 100% de las horas trabajadas van directo como horas extra especiales
                    extras_especiales = contado
                    tipo_extra_str = f"Extra Especial ({desc_dia})"
                    notas.append(f"Día {desc_dia} trabajado (100% extra especial)")
            elif tipo_dia == "descanso":
                # Descanso trabajado: jornada normal según área, exceso como extras de descanso
                normales = min(contado, base)
                extras = max(0, contado - base)
                if extras > 0:
                    tipo_extra_str = f"Extra {nombre_j} (Descanso)"
                notas.append(f"Descanso trabajado: {min_a_hhmm(normales)}")
                if extras > 0:
                    notas.append(f"Extras de descanso: {min_a_hhmm(extras)}")
            elif tipo_dia == "asueto_medio_dia":
                # Ley: solo 4 horas (240 min) son jornada normal; el resto son extras de asueto
                normales = min(contado, 240)
                extras_especiales = max(0, contado - 240)
                tipo_extra_str = "Extra Especial (Medio Día Asueto)" if extras_especiales > 0 else ""
                if extras_especiales > 0:
                    notas.append(f"Extras de asueto: {min_a_hhmm(extras_especiales)}")
            else:
                normales = min(contado, base)
                extras = max(0, contado - base)
                if extras > 0:
                    tipo_extra_str = f"Extra {nombre_j}"

            desc = 0
            if tipo_dia == "laboral":
                if reglas["penalizacion"] and tarde > int(reglas["tolerancia_min"]):
                    desc = min(int(reglas["descuento_min"]), normales)
                    normales -= desc
                    notas.append(f"Tardanza {tarde} min: -{min_a_hhmm(desc)}")
                elif tarde > 0:
                    notas.append(f"Entró {tarde} min tarde")
                if fuera:
                    notas.append("Entrada fuera de los rangos de jornada")

            turnos.append({
                "area": area, "id": pid, "nombre": nombre, "sede": sede,
                "entrada": ent, "salida": sal, "jornada": nombre_j, "detalle_jornada": detalle_j,
                "hora_oficial": min_a_hhmm(ref), "min_tarde": tarde,
                "total_real": total_real, "total_contado": contado,
                "normales": normales, "extras": extras, "extras_especiales": extras_especiales,
                "tipo_extra": tipo_extra_str,
                "descuento": desc, "notas": "; ".join(notas), "tipo_dia": tipo_dia, "desc_dia": desc_dia,
            })

        # --- Agregar turnos manuales para correcciones que no tienen datos de Zlink ---
    for (pid, fecha_str), corr in correcciones.items():
        try:
            fecha = datetime.strptime(fecha_str, "%Y-%m-%d").date()
        except Exception:
            continue
        # Saltar si ya hay un turno de Zlink para este pid y fecha
        ya_existe = any(
            t["id"] == pid and t.get("entrada") is not None and t["entrada"].date() == fecha
            for t in turnos
        )
        if ya_existe:
            continue
        if pid not in info:
            # Trabajador sin marcaciones en Zlink (solo entrada manual): tomar datos de la config
            p_cfg = cfg["personal"].get(pid, {})
            nombre = p_cfg.get("nombre", pid)
            sede = p_cfg.get("sede", "")
        else:
            nombre, sede = info[pid]["nombre"], info[pid]["sede"]
        reglas = reglas_efectivas(cfg, pid)
        area = reglas["area"]

        ent_t = corr.get("entrada")
        sal_t = corr.get("salida")
        if ent_t is None:
            continue  # No se puede crear sin entrada

        ent = datetime.combine(fecha, ent_t)
        sal = None
        if sal_t is not None:
            sal = datetime.combine(fecha, sal_t)
            if sal < ent:
                sal += timedelta(days=1)

        fechas_trabajadas_local = {fecha}
        tipo_dia, desc_dia = clasificar_dia(fecha, pid, cfg, sede, fechas_trabajadas_local)

        e_min_real = ent.hour * 60 + ent.minute
        nombre_j, detalle_j, ref, tarde, fuera = detectar_jornada(e_min_real, cfg)
        base_val = hhmm_a_min(reglas.get("base_" + nombre_j.lower(), "08:00"))
        base = base_val if base_val and base_val > 0 else 480

        # Tolerancia entrada por área
        tol_entrada_area = int(reglas.get("tol_entrada_min", 0))
        e_min_efectivo = e_min_real
        if ref is not None and tol_entrada_area > 0:
            if e_min_real <= ref:
                diff_antes = ref - e_min_real
                if 0 < diff_antes <= tol_entrada_area:
                    e_min_efectivo = ref
                    tarde = 0
            else:
                diff_despues = e_min_real - ref
                if 0 < diff_despues <= tol_entrada_area:
                    e_min_efectivo = ref + 60
                    tarde = 0

        fin_turno_min = ref + base if ref is not None else e_min_real + base

        s_min_real = sal.hour * 60 + sal.minute if sal else e_min_real
        if sal and sal.date() > ent.date():
            s_min_real += 1440

        tol_salida_area = int(reglas.get("tol_salida_min", 0))
        s_min_efectivo = s_min_real
        if tol_salida_area > 0 and sal and s_min_real >= fin_turno_min:
            diff_despues = s_min_real - fin_turno_min
            if 0 <= diff_despues <= tol_salida_area:
                s_min_efectivo = fin_turno_min

        total_real = s_min_efectivo - e_min_efectivo
        desc_comida = int(reglas.get("desc_comida_min", 0))
        notas = ["Entrada manual (sin marca en Zlink)"]
        if desc_comida > 0 and total_real > 0:
            desc_comida_aplicado = min(desc_comida, total_real)
            total_real -= desc_comida_aplicado
            notas.append(f"Descuento comida {desc_comida_aplicado} min")
        contado = redondear(total_real, reglas["redondeo"], reglas["redondeo_dir"])

        normales = 0
        extras = 0
        extras_especiales = 0
        tipo_extra_str = ""

        if tipo_dia in ("asueto", "feriado"):
            # En asueto nocturno la jornada máxima normal es de 6h; el resto son extras de asueto
            if nombre_j == "Nocturna":
                normales = min(contado, 360)
                extras_especiales = max(0, contado - 360)
                tipo_extra_str = f"Extra Especial ({desc_dia})" if extras_especiales > 0 else ""
                if extras_especiales > 0:
                    notas.append(f"Extras de asueto nocturno: {min_a_hhmm(extras_especiales)}")
                if normales > 0:
                    notas.append(f"Asueto trabajado: {min_a_hhmm(normales)}")
            else:
                extras_especiales = contado
                tipo_extra_str = f"Extra Especial ({desc_dia})"
                notas.append(f"Día {desc_dia} trabajado (100% extra especial)")
        elif tipo_dia == "descanso":
            # Descanso trabajado: jornada normal según área, exceso como extras de descanso
            normales = min(contado, base)
            extras = max(0, contado - base)
            if extras > 0:
                tipo_extra_str = f"Extra {nombre_j} (Descanso)"
            notas.append(f"Descanso trabajado: {min_a_hhmm(normales)}")
            if extras > 0:
                notas.append(f"Extras de descanso: {min_a_hhmm(extras)}")
        elif tipo_dia == "asueto_medio_dia":
            mediodia = datetime.combine(fecha, time(12, 0))
            ref_sal = sal if sal else ent
            if ref_sal <= mediodia:
                normales = min(contado, base)
            elif ent >= mediodia:
                extras_especiales = contado
                tipo_extra_str = "Extra Especial (Medio Día Asueto)"
            else:
                mins_manana = int((mediodia - ent).total_seconds() // 60)
                mins_tarde = int((sal - mediodia).total_seconds() // 60) if sal else 0
                normales = min(mins_manana, base)
                extras_especiales = mins_tarde
                tipo_extra_str = "Extra Especial (Medio Día Asueto)"
        else:
            normales = min(contado, base)
            extras = max(0, contado - base)
            if extras > 0:
                tipo_extra_str = f"Extra {nombre_j}"

        desc = 0
        if tipo_dia == "laboral":
            if reglas["penalizacion"] and tarde > int(reglas["tolerancia_min"]):
                desc = min(int(reglas["descuento_min"]), normales)
                normales -= desc
                notas.append(f"Tardanza {tarde} min: -{min_a_hhmm(desc)}")
            elif tarde > 0:
                notas.append(f"Entró {tarde} min tarde")
            if fuera:
                notas.append("Entrada fuera de los rangos de jornada")

        turnos.append({
            "area": area, "id": pid, "nombre": nombre, "sede": sede,
            "entrada": ent, "salida": sal, "jornada": nombre_j, "detalle_jornada": detalle_j,
            "hora_oficial": min_a_hhmm(ref), "min_tarde": tarde,
            "total_real": total_real, "total_contado": contado,
            "normales": normales, "extras": extras, "extras_especiales": extras_especiales,
            "tipo_extra": tipo_extra_str,
            "descuento": desc, "notas": "; ".join(notas), "tipo_dia": tipo_dia, "desc_dia": desc_dia,
        })

    # --- marcaciones sueltas (incompletas)
        ent_min = [e.hour * 60 + e.minute for e, _ in pares]
        sal_min = [s.hour * 60 + s.minute for _, s in pares]
        for idx, m in sueltas:
            tipo = _clasificar_huerfana(m.hour * 60 + m.minute, ent_min, sal_min)
            nota = "Sin pareja dentro del límite de horas por turno"
            if idx == len(limpias) - 1 and m.date() == ultima_fecha:
                nota = "ÁÅ¡ltima marcación del período: puede ser un turno en curso"
            elif idx == 0 and m.date() == primera_fecha:
                nota = "Primera marcación del período: puede ser salida de un turno anterior"
            incidencias.append({
                "area": area, "id": pid, "nombre": nombre, "sede": sede,
                "fecha": m.date(), "hora": m.time().replace(second=0),
                "tipo": tipo, "nota": nota,
            })

    orden = list(cfg["areas"].keys())

    def clave_area(a):
        return orden.index(a) if a in orden else len(orden)

    turnos.sort(key=lambda t: (clave_area(t["area"]), t["nombre"].lower(), t["entrada"]))
    incidencias.sort(key=lambda t: (clave_area(t["area"]), t["nombre"].lower(), t["fecha"], t["hora"]))

    personas = {}
    for pid, d in info.items():
        r = reglas_efectivas(cfg, pid)
        personas[pid] = {"nombre": d["nombre"], "sede": d["sede"], "area": r["area"]}

    # Construir detalle diario completo (todos los días del período para cada persona)
    dias_periodo = []
    if primera_fecha and ultima_fecha:
        curr = primera_fecha
        while curr <= ultima_fecha:
            dias_periodo.append(curr)
            curr += timedelta(days=1)

    # Mapear turnos por (pid, fecha) Á¢â¬â permite múltiples turnos por día
    turnos_map = defaultdict(list)
    for t in turnos:
        if t.get("entrada"):
            turnos_map[(t["id"], t["entrada"].date())].append(t)
    fechas_trabajadas_por_pid = defaultdict(set)
    for t in turnos:
        if t.get("entrada"):
            fechas_trabajadas_por_pid[t["id"]].add(t["entrada"].date())

    detalle_diario = []
    for pid, p_info in personas.items():
        nombre, sede, area = p_info["nombre"], p_info["sede"], p_info["area"]
        f_trab = fechas_trabajadas_por_pid[pid]
        for d_fecha in dias_periodo:
            turnos_del_dia = turnos_map.get((pid, d_fecha), [])
            if turnos_del_dia:
                # Uno o varios turnos trabajados ese día
                for turno in turnos_del_dia:
                    detalle_diario.append(turno)
            else:
                # Día sin marcación (Descanso, Asueto, Feriado o Ausencia)
                tipo_dia, desc_dia = clasificar_dia(d_fecha, pid, cfg, sede, f_trab)
                estado_str = "Ausencia"
                if tipo_dia == "descanso":
                    estado_str = "Descanso"
                elif tipo_dia in ("asueto", "asueto_medio_dia"):
                    estado_str = f"Asueto ({desc_dia})"
                elif tipo_dia == "feriado":
                    estado_str = f"Feriado ({desc_dia})"

                detalle_diario.append({
                    "area": area, "id": pid, "nombre": nombre, "sede": sede,
                    "entrada": None, "salida": None, "jornada": "-", "detalle_jornada": estado_str,
                    "hora_oficial": "-", "min_tarde": 0,
                    "total_real": 0, "total_contado": 0,
                    "normales": 0, "extras": 0, "extras_especiales": 0,
                    "tipo_extra": "", "descuento": 0, "notas": f"Día sin marcas: {estado_str}",
                    "tipo_dia": tipo_dia, "desc_dia": desc_dia, "fecha_ficticia": datetime.combine(d_fecha, time(0, 0))
                })

    detalle_diario.sort(key=lambda t: (
        clave_area(t["area"]),
        t["nombre"].lower(),
        t["entrada"].date() if t["entrada"] is not None else t["fecha_ficticia"].date()
    ))

    periodo = ""
    if fechas:
        periodo = f"{min(fechas):%d/%m/%Y} al {max(fechas):%d/%m/%Y}"
    return {"turnos": turnos, "detalle_diario": detalle_diario, "incidencias": incidencias, "personas": personas,
            "periodo": periodo, "orden_areas": orden}


# ----------------------------------------------------------------------------
# TABLAS PARA LA INTERFAZ (texto HH:MM)
# ----------------------------------------------------------------------------
def _sal_txt(t):
    s = t["salida"].strftime("%H:%M")
    dias = (t["salida"].date() - t["entrada"].date()).days
    return s + (f" (+{dias} día)" if dias else "")


def tabla_detalle(res):
    filas = []
    lista_det = res.get("detalle_diario", res["turnos"])
    for t in lista_det:
        if t["entrada"] is not None:
            f_str = t["entrada"].strftime("%d/%m/%Y")
            d_str = DIAS[t["entrada"].weekday()]
            ent_str = t["entrada"].strftime("%H:%M")
            sal_str = _sal_txt(t)
        else:
            f_dt = t["fecha_ficticia"]
            f_str = f_dt.strftime("%d/%m/%Y")
            d_str = DIAS[f_dt.weekday()]
            ent_str = "-"
            sal_str = "-"

        filas.append({
            "Área": t["area"], "ID": t["id"], "Trabajador": t["nombre"], "Sede (Zlink)": t["sede"],
            "Fecha": f_str, "Día": d_str,
            "Entrada": ent_str, "Salida": sal_str,
            "Jornada": t["jornada"], "Total real": min_a_hhmm(t["total_real"]),
            "Total contado": min_a_hhmm(t["total_contado"]),
            "Horas normales": min_a_hhmm(t["normales"]), "Horas extras": min_a_hhmm(t["extras"] + t.get("extras_especiales", 0)),
            "Tipo de extra": t["tipo_extra"], "Descuento tardanza": min_a_hhmm(t["descuento"]),
            "Notas": t["notas"],
        })
    return filas


def tabla_resumen(res):
    acum = {}
    for pid, p in res["personas"].items():
        acum[pid] = {"Área": p["area"], "ID": pid, "Trabajador": p["nombre"], "Sede (Zlink)": p["sede"],
                     "n": 0, "tot": 0, "nor": 0, "ext": 0, "ext_esp": 0, "ext_diurna": 0, "ext_mixta": 0, "ext_nocturna": 0,
                     "turnos_diurnos": 0, "turnos_mixtos": 0, "turnos_nocturnos": 0, "desc": 0, "tdf": 0}
    for t in res["turnos"]:
        pid = t["id"]
        if pid not in acum:
            acum[pid] = {"Área": t.get("area", SIN_AREA), "ID": pid, "Trabajador": t.get("nombre", pid), "Sede (Zlink)": t.get("sede", ""),
                         "n": 0, "tot": 0, "nor": 0, "ext": 0, "ext_esp": 0, "ext_diurna": 0, "ext_mixta": 0, "ext_nocturna": 0,
                         "turnos_diurnos": 0, "turnos_mixtos": 0, "turnos_nocturnos": 0, "desc": 0, "tdf": 0}
        a = acum[pid]
        a["n"] += 1
        a["tot"] += t["total_contado"]
        a["nor"] += t["normales"]
        a["ext"] += t["extras"]
        a["ext_esp"] += t.get("extras_especiales", 0)
        a["desc"] += t["descuento"]

        # Contar turnos de descanso / feriado / asueto
        tipo_dia = t.get("tipo_dia", "")
        if tipo_dia in ("asueto", "feriado", "descanso", "asueto_medio_dia"):
            a["tdf"] += 1

        jornada = t.get("jornada", "")
        if tipo_dia not in ("asueto", "feriado", "descanso", "asueto_medio_dia"):
            if jornada == "Diurna":
                a["turnos_diurnos"] += 1
            elif jornada == "Mixta":
                a["turnos_mixtos"] += 1
            elif jornada == "Nocturna":
                a["turnos_nocturnos"] += 1

        jornada = t.get("jornada", "")
        extras = t.get("extras", 0)
        if extras > 0:
            if jornada == "Diurna":
                a["ext_diurna"] += extras
            elif jornada == "Mixta":
                a["ext_mixta"] += extras
            elif jornada == "Nocturna":
                a["ext_nocturna"] += extras

    orden = res["orden_areas"]
    filas = sorted(acum.values(), key=lambda a: (orden.index(a["Área"]) if a["Área"] in orden else 99,
                                                 a["Trabajador"].lower()))
    return [{
        "Área": a["Área"], "ID": a["ID"], "Trabajador": a["Trabajador"], "Sede (Zlink)": a["Sede (Zlink)"],
        "Turnos completos": a["n"] - a["tdf"], "Turnos diurnos": a["turnos_diurnos"], "Turnos mixtos": a["turnos_mixtos"],
        "Turnos nocturnos": a["turnos_nocturnos"], "Turnos descanso/feriado": a["tdf"], "Total trabajado": min_a_hhmm(a["tot"]),
        "Horas extras": min_a_hhmm(a["ext"]),
        "Horas extras diurnas": min_a_hhmm(a["ext_diurna"]),
        "Horas extras mixtas": min_a_hhmm(a["ext_mixta"]),
        "Horas extras nocturnas": min_a_hhmm(a["ext_nocturna"]),
        "Horas extras especiales": min_a_hhmm(a["ext_esp"]),
        "Descuento tardanza": min_a_hhmm(a["desc"]),
    } for a in filas]


def tabla_auditoria(res):
    comp = Counter(t["id"] for t in res["turnos"])
    se, ss, ind = Counter(), Counter(), Counter()
    for x in res["incidencias"]:
        if x["tipo"].startswith("Solo entrada"):
            se[x["id"]] += 1
        elif x["tipo"].startswith("Solo salida"):
            ss[x["id"]] += 1
        else:
            ind[x["id"]] += 1
    orden = res["orden_areas"]
    filas = []
    for pid, p in res["personas"].items():
        inc = se[pid] + ss[pid] + ind[pid]
        tot = comp[pid] + inc
        filas.append({
            "Área": p["area"], "ID": pid, "Trabajador": p["nombre"], "Sede (Zlink)": p["sede"],
            "Turnos completos": comp[pid], "Solo entrada": se[pid], "Solo salida": ss[pid],
            "Indeterminadas": ind[pid], "% completo": round(100 * comp[pid] / tot, 1) if tot else 0.0,
            "Estado": "Á¢Åâ Completo" if inc == 0 else "Á¢Å¡Â  Con incidencias",
        })
    filas.sort(key=lambda a: (orden.index(a["Área"]) if a["Área"] in orden else 99, a["Trabajador"].lower()))
    return filas


def tabla_incidencias(res):
    return [{
        "Área": x["area"], "ID": x["id"], "Trabajador": x["nombre"], "Sede (Zlink)": x["sede"],
        "Fecha": x["fecha"].strftime("%d/%m/%Y"), "Hora": x["hora"].strftime("%H:%M"),
        "Tipo": x["tipo"], "Nota": x["nota"],
    } for x in res["incidencias"]]


# ----------------------------------------------------------------------------
# EXCEL FINAL
# ----------------------------------------------------------------------------
F = "Arial"
GRIS_OSCURO = PatternFill("solid", fgColor="404040")
GRIS_MEDIO = PatternFill("solid", fgColor="808080")
GRIS_CLARO = PatternFill("solid", fgColor="D9D9D9")
GRIS = PatternFill("solid", fgColor="F2F2F2")
AMARILLO = PatternFill("solid", fgColor="FFF2CC")
NARANJA = PatternFill("solid", fgColor="F8CBAD")
VERDE = PatternFill("solid", fgColor="C6EFCE")
ROJO = PatternFill("solid", fgColor="FFC7CE")
FINO = Side(style="thin", color="BFBFBF")
BORDE = Border(left=FINO, right=FINO, top=FINO, bottom=FINO)
DUR = "[hh]:mm"


def _fr(minutos):
    return minutos / 1440.0


def _enc(ws, fila, titulos):
    for j, t in enumerate(titulos, 1):
        c = ws.cell(row=fila, column=j, value=t)
        c.font = Font(name=F, bold=True, color="FFFFFF", size=10)
        c.fill = GRIS_OSCURO
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDE
    ws.row_dimensions[fila].height = 34


def _anchos(ws, anchos):
    for j, a in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(j)].width = a


def _celda(ws, fila, col, valor, fmt=None, izq=False, negrita=False, fill=None, wrap=False):
    c = ws.cell(row=fila, column=col, value=valor)
    c.font = Font(name=F, size=10, bold=negrita)
    c.border = BORDE
    c.alignment = Alignment(horizontal="left" if izq else "center", vertical="center", wrap_text=wrap)
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    return c


def _proteger_hoja(ws, password="AsisGo2026"):
    """Bloquea la hoja para que nadie pueda editar celdas (solo lectura e impresión)."""
    ws.protection.sheet = True
    ws.protection.password = password
    ws.protection.formatCells = False
    ws.protection.insertColumns = False
    ws.protection.insertRows = False
    ws.protection.deleteColumns = False
    ws.protection.deleteRows = False
    ws.protection.sort = False
    ws.protection.autoFilter = False
    ws.protection.pivotTables = False


def generar_excel(res, cfg, solo_hoja=None):
    """Devuelve los bytes del .xlsx final.
    solo_hoja: None (ambas), "Resumen" o "Detalle".
    """
    cfg = completar_config(cfg)
    wb = Workbook()
    periodo = res.get("periodo", "")
    orden = res["orden_areas"]
    lista_det = res.get("detalle_diario", res["turnos"])
    areas_presentes = [a for a in orden if any(t["area"] == a for t in lista_det)]
    filas_res = tabla_resumen(res)

    hacer_resumen = (solo_hoja is None) or (solo_hoja == "Resumen")
    hacer_detalle = (solo_hoja is None) or (solo_hoja == "Detalle")

    # =============== HOJA 1: RESUMEN POR ÁREA ===============
    if hacer_resumen:
        ws = wb.active
        ws.title = "Resumen por Área"
        ws["A1"] = "Resumen de Turnos y Horas por Area" + (f" - {periodo}" if periodo else "")
        ws["A1"].font = Font(name=F, bold=True, size=13)

        tot_global_ext_diurna = 0
        tot_global_ext_mixta = 0
        tot_global_ext_nocturna = 0
        fila = 3
        tot_global_turnos = 0
        tot_global_turnos_diurnos = 0
        tot_global_turnos_mixtos = 0
        tot_global_turnos_nocturnos = 0
        tot_global_turnos_tdf = 0
        tot_global_normales = 0
        tot_global_extras = 0
        tot_global_desc = 0

        for area in areas_presentes:
            pers_area = [f for f in filas_res if f["Área"] == area]
            if not pers_area:
                continue
            n = len(pers_area)
            suma_turnos = sum(f["Turnos completos"] for f in pers_area)
            suma_normales = 0
            suma_extras = sum(_mm(f["Horas extras"]) for f in pers_area)
            suma_desc = sum(_mm(f["Descuento tardanza"]) for f in pers_area)

            # Encabezado de área
            ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=8)
            c = ws.cell(row=fila, column=1, value=f"ÁREA: {area}   ({n} trabajador(es))")
            c.font = Font(name=F, bold=True, color="FFFFFF", size=11)
            c.fill = GRIS_MEDIO
            c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
            ws.row_dimensions[fila].height = 20
            fila += 1

            # Encabezados de columna
            headers = ["ID", "Trabajador", "Sede", "Turnos", "Turnos Diurnos", "Turnos Mixtos", "Turnos Nocturnos", "Turnos Descanso/Feriado",
                        "Horas Extras Diurnas", "Horas Extras Mixtas", "Horas Extras Nocturnas", "Total Horas Extras", "Horas Extras Asueto"]
            for j, h in enumerate(headers, 1):
                cell = ws.cell(row=fila, column=j, value=h)
                cell.font = Font(name=F, bold=True, color="FFFFFF", size=10)
                cell.fill = GRIS_OSCURO
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cell.border = BORDE
            ws.row_dimensions[fila].height = 28
            fila += 1

            for f in pers_area:
                mm_diurna = _mm(f["Horas extras diurnas"])
                mm_mixta = _mm(f["Horas extras mixtas"])
                mm_noct = _mm(f["Horas extras nocturnas"])
                mm_total_ext = _mm(f["Horas extras"])

                vals = [
                    (f["ID"], None),
                    (f["Trabajador"], None),
                    (f["Sede (Zlink)"], None),
                    (f["Turnos completos"], "0"),
                    (f["Turnos diurnos"], "0"),
                    (f["Turnos mixtos"], "0"),
                    (f["Turnos nocturnos"], "0"),
                    (f["Turnos descanso/feriado"], "0"),
                    (_fr(mm_diurna), DUR),
                    (_fr(mm_mixta), DUR),
                    (_fr(mm_noct), DUR),
                    (_fr(mm_total_ext), DUR),
                    (_fr(_mm(f["Horas extras especiales"])), DUR),
                ]
                for j, (v, fmt) in enumerate(vals, 1):
                    _celda(ws, fila, j, v, fmt, izq=(j in (1, 2, 3)))
                fila += 1

            # Sin fila de subtotal por área: solo una fila de separación
            ws.row_dimensions[fila].height = 6
            fila += 1

            tot_global_turnos += suma_turnos
            tot_global_turnos_diurnos += sum(f["Turnos diurnos"] for f in pers_area)
            tot_global_turnos_mixtos += sum(f["Turnos mixtos"] for f in pers_area)
            tot_global_turnos_nocturnos += sum(f["Turnos nocturnos"] for f in pers_area)
            tot_global_turnos_tdf += sum(f["Turnos descanso/feriado"] for f in pers_area)
            tot_global_normales += suma_normales
            tot_global_extras += suma_extras
            tot_global_ext_diurna += sum(_mm(f["Horas extras diurnas"]) for f in pers_area)
            tot_global_ext_mixta += sum(_mm(f["Horas extras mixtas"]) for f in pers_area)
            tot_global_ext_nocturna += sum(_mm(f["Horas extras nocturnas"]) for f in pers_area)
            tot_global_desc += suma_desc

        # Total general
        ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=3)
        c = ws.cell(row=fila, column=1, value="TOTAL GENERAL")
        c.font = Font(name=F, bold=True, color="FFFFFF", size=11)
        c.fill = GRIS_OSCURO
        c.alignment = Alignment(horizontal="right", vertical="center")
        NC1 = 13
        for j in range(4, NC1 + 1):
            _celda(ws, fila, j, None, fill=GRIS_OSCURO)
        _celda(ws, fila, 4, tot_global_turnos, "0", negrita=True, fill=GRIS_OSCURO)
        _celda(ws, fila, 5, tot_global_turnos_diurnos, "0", negrita=True, fill=GRIS_OSCURO)
        _celda(ws, fila, 6, tot_global_turnos_mixtos, "0", negrita=True, fill=GRIS_OSCURO)
        _celda(ws, fila, 7, tot_global_turnos_nocturnos, "0", negrita=True, fill=GRIS_OSCURO)
        _celda(ws, fila, 8, tot_global_turnos_tdf, "0", negrita=True, fill=GRIS_OSCURO)
        _celda(ws, fila, 9, _fr(tot_global_ext_diurna), DUR, negrita=True, fill=GRIS_OSCURO)
        _celda(ws, fila, 10, _fr(tot_global_ext_mixta), DUR, negrita=True, fill=GRIS_OSCURO)
        _celda(ws, fila, 11, _fr(tot_global_ext_nocturna), DUR, negrita=True, fill=GRIS_OSCURO)
        _celda(ws, fila, 12, _fr(tot_global_extras), DUR, negrita=True, fill=GRIS_OSCURO)
        _celda(ws, fila, 13, _fr(tot_global_desc), DUR, negrita=True, fill=GRIS_OSCURO)
        for j in range(1, NC1 + 1):
            ws.cell(row=fila, column=j).border = BORDE
# tamaño de celdas resumen de turnos y horas por area
        _anchos(ws, [16, 30, 20, 10, 12, 12, 12, 18, 22, 16, 22, 16, 24, 16, 20, 18, 20])
        _proteger_hoja(ws)

    # =============== HOJA 2: DETALLE DIARIO ===============
    if hacer_detalle:
        if wb.active.title == "Resumen por Área":
            ws2 = wb.create_sheet("Detalle Diario")
        else:
            ws2 = wb.active
            ws2.title = "Detalle Diario"
        ws2["A1"] = "Detalle diario por trabajador" + (f" - {periodo}" if periodo else "")
        ws2["A1"].font = Font(name=F, bold=True, size=13)

        fila = 3
        headers2 = ["Trabajador", "ID", "Fecha", "Día", "Entrada", "Salida", "Jornada",
                    "Horas Normales",
                    "Horas Extras Diurnas", "Horas Extras Mixtas", "Horas Extras Nocturnas",
                    "Total Horas Extras", "Descuento Tardanza", "Notas"]
        NC2 = len(headers2)

        for area in areas_presentes:
            ts = [t for t in lista_det if t["area"] == area]
            if not ts:
                continue
            npers = len({t["id"] for t in ts})
            ws2.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=NC2)
            c = ws2.cell(row=fila, column=1, value=f"ÁREA: {area}   ({npers} trabajador(es))")
            c.font = Font(name=F, bold=True, color="FFFFFF", size=11)
            c.fill = GRIS_MEDIO
            c.alignment = Alignment(horizontal="center", vertical="center")
            ws2.row_dimensions[fila].height = 20
            fila += 1

            for j, h in enumerate(headers2, 1):
                cell = ws2.cell(row=fila, column=j, value=h)
                cell.font = Font(name=F, bold=True, color="FFFFFF", size=10)
                cell.fill = GRIS_OSCURO
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.border = BORDE
            ws2.row_dimensions[fila].height = 18
            fila += 1

            # Ordenar por trabajador y fecha para agrupar visualmente
            ts_ordenado = sorted(ts, key=lambda t: (t.get("nombre", ""), t["entrada"].date() if t.get("entrada") is not None else t["fecha_ficticia"].date()))
            pid_anterior = None

            for t in ts_ordenado:
                pid_actual = t.get("id")
                # Insertar separador entre trabajadores (excepto el primero)
                if pid_actual != pid_anterior and pid_anterior is not None:
                    ws2.row_dimensions[fila].height = 5
                    for j in range(1, NC2 + 1):
                        _celda(ws2, fila, j, None, fill=GRIS_CLARO)
                    fila += 1
                pid_anterior = pid_actual

                if t["entrada"] is not None:
                    f_str = t["entrada"].strftime("%d/%m/%Y")
                    d_str = DIAS[t["entrada"].weekday()]
                    ent_str = t["entrada"].strftime("%H:%M")
                    salida_txt = t["salida"].strftime("%H:%M")
                    dias = (t["salida"].date() - t["entrada"].date()).days
                    if dias:
                        salida_txt += f" (+{dias}d)"
                else:
                    f_dt = t["fecha_ficticia"]
                    f_str = f_dt.strftime("%d/%m/%Y")
                    d_str = DIAS[f_dt.weekday()]
                    ent_str = "-"
                    salida_txt = "-"

                jornada = t.get("jornada", "")
                mm_normales = t.get("normales", 0)
                mm_extras = t.get("extras", 0)
                mm_extras_esp = t.get("extras_especiales", 0)
                mm_desc = t.get("descuento", 0)

                if jornada == "Diurna":
                    mm_diurna = mm_extras + mm_extras_esp
                    mm_mixta = 0
                    mm_noct = 0
                elif jornada == "Mixta":
                    mm_diurna = 0
                    mm_mixta = mm_extras + mm_extras_esp
                    mm_noct = 0
                elif jornada == "Nocturna":
                    mm_diurna = 0
                    mm_mixta = 0
                    mm_noct = mm_extras + mm_extras_esp
                else:
                    mm_diurna = 0
                    mm_mixta = 0
                    mm_noct = 0

                mm_total_ext = mm_extras + mm_extras_esp

                vals = [
                    (t["nombre"], None),
                    (t["id"], None),
                    (f_str, None),
                    (d_str, None),
                    (ent_str, None),
                    (salida_txt, None),
                    (t["jornada"], None),
                    (_fr(mm_normales), DUR),
                    (_fr(mm_diurna), DUR),
                    (_fr(mm_mixta), DUR),
                    (_fr(mm_noct), DUR),
                    (_fr(mm_total_ext), DUR),
                    (_fr(mm_desc), DUR),
                    (t["notas"], None),
                ]
                for j, (v, fmt) in enumerate(vals, 1):
                    _celda(ws2, fila, j, v, fmt, wrap=(j == NC2))
                fila += 1

            # Sin fila de subtotal por área: solo una fila de separación
            ws2.row_dimensions[fila].height = 6
            fila += 1
#tamaños de celdas detalle diario
        _anchos(ws2, [30, 18, 12, 10, 10, 13, 12, 18, 20, 18, 20, 20, 20, 35])
        _proteger_hoja(ws2)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()

# PLANTILLA DE ASIGNACIÁâN DE PERSONAL -> ÁREA
# ----------------------------------------------------------------------------
def generar_pdf_resumen(res, cfg):
    """Genera un PDF con el resumen por área y detalle diario."""
    from fpdf import FPDF

    cfg = completar_config(cfg)
    periodo = res.get("periodo", "")
    orden = res["orden_areas"]
    areas_presentes = [a for a in orden if any(t["area"] == a for t in res["turnos"])]
    filas_res = tabla_resumen(res)

    # Si todas las areas presentes usan "Minutaje exacto", el PDF muestra minutos (ej. 311)
    # en lugar de hh:mm (ej. 5:11).
    en_minutos = bool(areas_presentes) and all(
        (cfg["areas"].get(a) or {}).get("redondeo", "exacto") == "exacto" for a in areas_presentes
    )

    def fmt(minutos):
        minutos = int(minutos or 0)
        return f"{minutos}" if en_minutos else min_a_hhmm(minutos)

    class PDF(FPDF):
        def header(self):
            self.set_font("Helvetica", "B", 14)
            self.set_fill_color(64, 64, 64)
            self.set_text_color(255, 255, 255)
            self.cell(0, 10, "Resumen de Asistencia - ZKBio Zlink", new_x="LMARGIN", new_y="NEXT", align="C", fill=True)
            self.set_font("Helvetica", "", 10)
            self.set_text_color(100, 100, 100)
            subt = f"Periodo: {periodo}" if periodo else ""
            subt += "   |   Valores en minutos" if en_minutos else "   |   Horas en formato hh:mm"
            self.cell(0, 8, subt, new_x="LMARGIN", new_y="NEXT", align="C")
            self.ln(4)

        def footer(self):
            self.set_y(-15)
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(120, 120, 120)
            self.cell(0, 10, f"Pagina {self.page_no()}", align="C")

    # Hoja horizontal (A4 apaisado): 297 - 10 - 10 = 277 mm utiles
    pdf = PDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    col_widths = [26, 78, 17, 13, 21, 20, 23, 19, 21, 18]   # = 256 mm
    if en_minutos:
        headers = ["ID", "Trabajador", "Sede", "Turnos", "Min. Diurnas", "Min. Mixtas",
                   "Min. Nocturnas", "Min. Espec.", "Min. Extras", "Min. Desc."]
    else:
        headers = ["ID", "Trabajador", "Sede", "Turnos", "Ext. Diurnas", "Ext. Mixtas",
                   "Ext. Nocturnas", "Ext. Espec.", "Total Extras", "Descuento"]

    def _fit(txt, ancho, margen=1.5):
        """Recorta el texto para que no invada la columna vecina."""
        txt = "" if txt is None else str(txt)
        limite = ancho - margen
        if pdf.get_string_width(txt) <= limite:
            return txt
        while txt and pdf.get_string_width(txt + "...") > limite:
            txt = txt[:-1]
        return (txt + "...") if txt else ""

    def _encabezado(area, n):
        """Titulo de area + fila de encabezados de la tabla."""
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(128, 128, 128)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(0, 8, f"AREA: {area}   ({n} trabajador(es))", new_x="LMARGIN", new_y="NEXT", fill=True)
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_fill_color(128, 128, 128)
        for i, h in enumerate(headers):
            pdf.cell(col_widths[i], 7, h, border=1, align="C", fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", "", 8)

    # Resumen por área
    for area in areas_presentes:
        pers_area = [f for f in filas_res if f["Área"] == area]
        if not pers_area:
            continue
        n = len(pers_area)

        if pdf.get_y() + 20 > pdf.h - pdf.b_margin:
            pdf.add_page()
        _encabezado(area, n)
        pdf.set_fill_color(242, 242, 242)
        fill = False
        for f in pers_area:
            if pdf.get_y() + 6 > pdf.h - pdf.b_margin:
                pdf.add_page()
                _encabezado(area, n)
                pdf.set_fill_color(242, 242, 242)
            mm_diur = _mm(f["Horas extras diurnas"])
            mm_mixta = _mm(f["Horas extras mixtas"])
            mm_noct = _mm(f["Horas extras nocturnas"])
            mm_espec = _mm(f["Horas extras especiales"])
            mm_extras = _mm(f["Horas extras"])
            mm_desc = _mm(f["Descuento tardanza"])
            valores = [
                _fit(f["ID"], col_widths[0]),
                _fit(f["Trabajador"], col_widths[1]),
                _fit(f["Sede (Zlink)"], col_widths[2]),
                str(f["Turnos completos"]),
                fmt(mm_diur),
                fmt(mm_mixta),
                fmt(mm_noct),
                fmt(mm_espec),
                fmt(mm_extras),
                fmt(mm_desc),
            ]
            for i, v in enumerate(valores):
                pdf.cell(col_widths[i], 6, str(v), border=1, align="C", fill=fill)
            pdf.ln()
            fill = not fill

        pdf.ln(3)   # separacion entre areas (sin fila de subtotal)

    # Total general
    tot_turnos = sum(f["Turnos completos"] for f in filas_res)
    tot_diur = sum(_mm(f["Horas extras diurnas"]) for f in filas_res)
    tot_mixta = sum(_mm(f["Horas extras mixtas"]) for f in filas_res)
    tot_noct = sum(_mm(f["Horas extras nocturnas"]) for f in filas_res)
    tot_espec = sum(_mm(f["Horas extras especiales"]) for f in filas_res)
    tot_extras = sum(_mm(f["Horas extras"]) for f in filas_res)
    tot_desc = sum(_mm(f["Descuento tardanza"]) for f in filas_res)

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_fill_color(64, 64, 64)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 8, "TOTAL GENERAL", new_x="LMARGIN", new_y="NEXT", align="C", fill=True)
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(0, 6, f"Turnos: {tot_turnos}   |   "
                   f"Ext. Diurnas: {fmt(tot_diur)}   |   Ext. Mixtas: {fmt(tot_mixta)}   |   "
                   f"Ext. Nocturnas: {fmt(tot_noct)}   |   Ext. Espec.: {fmt(tot_espec)}   |   "
                   f"Total Extras: {fmt(tot_extras)}   |   Descuento: {fmt(tot_desc)}",
                   new_x="LMARGIN", new_y="NEXT", align="C")

    buf = io.BytesIO()
    pdf.output(buf)
    return buf.getvalue()


def plantilla_personal(filas, cfg):
    """
    filas: lista de dicts con id, nombre, sede, area, penalizacion, redondeo, dia_descanso
    (valores internos). Devuelve bytes de un .xlsx editable.
    """
    cfg = completar_config(cfg)
    wb = Workbook()
    ws = wb.active
    ws.title = "Personal"
    _enc(ws, 1, ["ID", "Nombre", "Sede (Zlink)", "Área", "Penalización", "Redondeo", "Día Descanso"])
    for i, f in enumerate(filas, 2):
        vals = [f["id"], f["nombre"], f["sede"], f.get("area") or SIN_AREA,
                ETQ_PENAL.get(f.get("penalizacion", "heredar"), "Heredar"),
                ETQ_RED_PERSONA.get(f.get("redondeo", "heredar"), "Heredar"),
                f.get("dia_descanso", "Domingo")]
        for j, v in enumerate(vals, 1):
            _celda(ws, i, j, v, izq=(j in (2, 3, 4)))
    n = max(len(filas) + 1, 2)
    areas = list(cfg["areas"].keys())
    lista = wb.create_sheet("Listas")
    for i, a in enumerate(areas, 1):
        lista.cell(row=i, column=1, value=a)
    for i, d in enumerate(DIAS_DESCANSO, 1):
        lista.cell(row=i, column=2, value=d)
    dv_area = DataValidation(type="list", formula1=f"=Listas!$A$1:$A${len(areas)}", allow_blank=False)
    dv_pen = DataValidation(type="list", formula1='"Heredar,Sí,No"', allow_blank=False)
    dv_red = DataValidation(type="list", formula1='"Heredar,Exacto,Media hora,Hora completa"',
                            allow_blank=False)
    dv_desc = DataValidation(type="list", formula1=f'=Listas!$B$1:$B${len(DIAS_DESCANSO)}', allow_blank=False)
    for dv, col in ((dv_area, "D"), (dv_pen, "E"), (dv_red, "F"), (dv_desc, "G")):
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{n + 500}")
    ws.freeze_panes = "C2"
    _anchos(ws, [16, 38, 22, 24, 14, 16, 16])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def leer_plantilla_personal(fuente):
    """Lee la plantilla (o una lista con columnas ID y Área). Devuelve {id: {...}}."""
    if isinstance(fuente, (bytes, bytearray)):
        fuente = io.BytesIO(fuente)
    wb = load_workbook(fuente, data_only=True, read_only=True)
    ws = wb.worksheets[0]
    filas = list(ws.iter_rows(values_only=True))
    wb.close()
    if not filas:
        return {}
    enc = {_norm(c): j for j, c in enumerate(filas[0]) if c is not None}
    if "id" not in enc or "area" not in enc:
        raise ValueError("La plantilla debe tener al menos las columnas 'ID' y 'Área'.")
    inv_pen = {_norm(v): k for k, v in ETQ_PENAL.items()}
    inv_red = {_norm(v): k for k, v in ETQ_RED_PERSONA.items()}
    out = {}
    for f in filas[1:]:
        if not f or f[enc["id"]] in (None, ""):
            continue
        pid = str(f[enc["id"]]).strip()
        d = {"area": str(f[enc["area"]] or SIN_AREA).strip() or SIN_AREA}
        if "nombre" in enc and f[enc["nombre"]]:
            d["nombre"] = str(f[enc["nombre"]]).strip()
        if "sede (zlink)" in enc and f[enc["sede (zlink)"]]:
            d["sede"] = str(f[enc["sede (zlink)"]]).strip()
        if "penalizacion" in enc:
            d["penalizacion"] = inv_pen.get(_norm(f[enc["penalizacion"]]), "heredar")
        if "redondeo" in enc:
            d["redondeo"] = inv_red.get(_norm(f[enc["redondeo"]]), "heredar")
        if "dia descanso" in enc and f[enc["dia descanso"]]:
            val_desc = str(f[enc["dia descanso"]]).strip()
            if val_desc in DIAS_DESCANSO:
                d["dia_descanso"] = val_desc
        out[pid] = d
    return out


# ----------------------------------------------------------------------------
# EXPORTACIÁâN A CSV
# ----------------------------------------------------------------------------

def generar_csv_resumen(res, cfg):
    """Devuelve bytes de un CSV con el resumen por trabajador."""
    cfg = completar_config(cfg)
    filas = tabla_resumen(res)
    buf = io.StringIO()
    if not filas:
        return buf.getvalue().encode("utf-8")
    writer = csv.DictWriter(buf, fieldnames=list(filas[0].keys()), extrasaction="ignore")
    writer.writeheader()
    for f in filas:
        writer.writerow(f)
    return buf.getvalue().encode("utf-8")


def generar_csv_detalle(res, cfg):
    """Devuelve bytes de un CSV con el detalle diario."""
    cfg = completar_config(cfg)
    filas = tabla_detalle(res)
    buf = io.StringIO()
    if not filas:
        return buf.getvalue().encode("utf-8")
    writer = csv.DictWriter(buf, fieldnames=list(filas[0].keys()), extrasaction="ignore")
    writer.writeheader()
    for f in filas:
        writer.writerow(f)
    return buf.getvalue().encode("utf-8")


# ----------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Uso: python motor.py reporte_zlink.xlsx [salida.xlsx]")
        raise SystemExit(1)
    import database
    database.inicializar_db()
    cfg = database.obtener_config_completa()
    regs = leer_zlink(sys.argv[1])
    res = calcular(regs, cfg)
    salida = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(sys.argv[1])[0] + "_PROCESADO.xlsx"
    with open(salida, "wb") as fh:
        fh.write(generar_excel(res, cfg))
    print(f"Generado {salida}: {len(res['turnos'])} turnos, {len(res['incidencias'])} incidencias")


