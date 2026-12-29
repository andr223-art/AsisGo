# -*- coding: utf-8 -*-
"""
Procesador de asistencia ZKBio Zlink - Interfaz (Streamlit)

Ejecutar:   streamlit run app.py      (o doble clic en INICIAR.bat)
"""

from datetime import datetime, date, time
import os
import webbrowser

import pandas as pd
import streamlit as st

import motor
import database

DIAS_DESCANSO = ["Domingo", "Sábado", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Rotativo"]

# Inicializar base de datos SQLite (siembra la BD empaquetada si es la primera vez)
database.inicializar_db()

st.set_page_config(page_title="AsisGo", page_icon="AsisGo.ico", layout="wide")


# ----------------------------------------------------------------------------
# ESTILO (tarjetas, degradado, animaciones suaves)
# ----------------------------------------------------------------------------
st.markdown("""
<style>
/* Fondo global: paleta morada (radiales sobre #241d2e) */
html, body, [data-testid="stAppViewContainer"] { background-color: #0e2a38 !important; }
[data-testid="stAppViewContainer"] {
  background-image:
    radial-gradient(circle at 15% 15%, #2d5a6e 0%, transparent 45%),
    radial-gradient(circle at 85% 25%, #3a7d8c 0%, transparent 55%),
    radial-gradient(circle at 20% 85%, #2a4a5c 0%, transparent 50%),
    radial-gradient(circle at 30% 45%, #1e3a4a 0%, transparent 55%);
  background-attachment: fixed;
}
[data-testid="stHeader"] { background: transparent; }

@keyframes fadeUp { from {opacity:0; transform:translateY(14px);} to {opacity:1; transform:none;} }
.block-container { padding-top: 2rem; animation: fadeUp .55s ease-out; }

@keyframes waveMove {
  0% { transform: translateX(-50%); }
  100% { transform: translateX(0); }
}

.hero {
  background: linear-gradient(120deg,#3a7d8c 0%,#2a4a5c 45%,#1e3a4a 100%);
  color:#fff; padding:26px 32px; border-radius:18px; margin-bottom:18px;
  box-shadow:0 10px 30px rgba(0,0,0,.35); animation: fadeUp .6s ease-out;
  position: relative;
  overflow: hidden;
}

.hero::before,
.hero::after {
  content: "";
  position: absolute;
  bottom: 0;
  left: 0;
  width: 200%;
  height: 140px;
  background: rgba(255, 255, 255, 0.10);
  border-radius: 50% 50% 0 0;
  animation: waveMove 8s linear infinite;  /* velocidad rápida */
  z-index: 1;
}

.hero::after {
  bottom: -40px;
  height: 120px;
  background: rgba(255, 255, 255, 0.06);
  animation: waveMove 11s linear infinite reverse;
  z-index: 1;
}

.hero h1, .hero p {
  position: relative;
  z-index: 2;
  margin:0;
}

.hero h1 { font-size:1.9rem; color:#fff; }
.hero p  { margin:6px 0 0 0; opacity:.9; }

div[data-testid="stMetric"] {
  background: rgba(255,255,255,.05); border:1px solid rgba(74,144,164,.35);
  border-radius:14px; padding:14px 18px; transition: transform .2s ease, box-shadow .2s ease;
}
div[data-testid="stMetric"]:hover { transform: translateY(-4px); box-shadow:0 8px 20px rgba(0,0,0,.15); }
div[data-testid="stVerticalBlockBorderWrapper"] { transition: box-shadow .25s ease; }
div[data-testid="stVerticalBlockBorderWrapper"]:hover { box-shadow:0 6px 18px rgba(0,0,0,.10); }
.stButton > button, .stDownloadButton > button {
  border-radius:12px; transition: transform .15s ease, box-shadow .15s ease;
}
.stButton > button:hover, .stDownloadButton > button:hover { transform: translateY(-2px); box-shadow:0 6px 14px rgba(0,0,0,.18); }
.chip { display:inline-block; padding:4px 12px; margin:2px 6px 2px 0; border-radius:20px;
        background:rgba(74,144,164,.20); border:1px solid rgba(74,144,164,.45); font-size:.85rem; }

/* Animaciones de entrada */
@keyframes fadeIn { from {opacity:0;} to {opacity:1;} }
@keyframes slideIn { from {opacity:0; transform:translateY(12px);} to {opacity:1; transform:none;} }
@keyframes pulse { 0% {transform:scale(1);} 50% {transform:scale(1.03);} 100% {transform:scale(1);} }
@keyframes shake { 0%,100% {transform:translateX(0);} 25% {transform:translateX(-4px);} 75% {transform:translateX(4px);} }
@keyframes countUp { from {opacity:0; transform:translateY(6px);} to {opacity:1; transform:none;} }
@keyframes spin { to { transform:rotate(360deg); } }

.fade-in { animation: fadeIn .5s ease-out both; }
.slide-in { animation: slideIn .5s ease-out both; }
.pulse { animation: pulse 2s infinite; }
.count-up { animation: countUp .6s ease-out both; }

/* Efecto click en botones */
.stButton > button:active, .stDownloadButton > button:active {
  transform: translateY(0) scale(0.98);
}

/* Tarjetas con sombra suave */
div[data-testid="stVerticalBlockBorderWrapper"] {
  animation: fadeIn .4s ease-out both;
  box-shadow: 0 4px 12px rgba(0,0,0,.06);
  transition: box-shadow .25s ease, transform .2s ease;
}
div[data-testid="stVerticalBlockBorderWrapper"]:hover {
  box-shadow: 0 8px 20px rgba(0,0,0,.12);
  transform: translateY(-2px);
}

/* Estado vacío bonito */
.empty-state {
  display:flex; flex-direction:column; align-items:center; justify-content:center;
  text-align:center; padding:60px 20px; border-radius:20px;
  border:2px dashed rgba(255,255,255,.22); background:rgba(255,255,255,.04);
  margin:20px 0; animation: fadeIn .6s ease-out both;
}
.empty-state .icon { font-size:3rem; margin-bottom:12px; opacity:.7; }
.empty-state h3 { margin:8px 0 4px 0; font-size:1.25rem; }
.empty-state p { margin:0; opacity:.65; font-size:.95rem; }

/* Barra de progreso personalizada */
.custom-progress { height:8px; border-radius:4px; background:rgba(255,255,255,.10);
  overflow:hidden; margin:10px 0; }
.custom-progress-bar { height:100%; border-radius:4px;
  width:0%; transition: width .6s ease; }

/* Badges / etiquetas de estado */
.badge { display:inline-block; padding:2px 10px; border-radius:12px; font-size:.8rem;
  font-weight:600; margin-right:6px; }

/* Métricas con contador animado */
div[data-testid="stMetric"] {
  animation: slideIn .4s ease-out both;
}
div[data-testid="stMetric"] > div {
  animation: countUp .7s ease-out both;
}

/* Icono de carga */
.loader { display:inline-block; width:16px; height:16px; border:2px solid rgba(255,255,255,.25);
  border-top-color:currentColor; border-radius:50%; animation: spin .8s linear infinite;
  vertical-align:middle; margin-right:6px; }

/* Modo oscuro */
.dark-mode {
  background-color: #1a1a1a !important;
  color: #e0e0e0 !important;
}
.dark-mode .stApp, .dark-mode .main, .dark-mode .block-container {
  background-color: #1a1a1a !important;
  color: #e0e0e0 !important;
}
.dark-mode .stMetric, .dark-mode div[data-testid="stMetric"] {
  background-color: #2d2d2d !important;
  color: #e0e0e0 !important;
}
.dark-mode div[data-testid="stVerticalBlockBorderWrapper"] {
  background-color: #252525 !important;
  border-color: #3d3d3d !important;
  box-shadow: 0 4px 12px rgba(0,0,0,.4) !important;
}
.dark-mode .stButton > button, .dark-mode .stDownloadButton > button {
  background-color: #3d3d3d !important;
  color: #e0e0e0 !important;
  border-color: #555 !important;
}
.dark-mode .empty-state {
  background-color: #252525 !important;
  border-color: #444 !important;
  color: #e0e0e0 !important;
}
.dark-mode .empty-state p { color: #b0b0b0 !important; }
.dark-mode .stDataFrame, .dark-mode .stTable {
  background-color: #252525 !important;
}
.dark-mode .stSelectbox, .dark-mode .stTextInput, .dark-mode .stDateInput,
.dark-mode .stNumberInput, .dark-mode .stToggle {
  color: #e0e0e0 !important;
}
.dark-mode .stMarkdown, .dark-mode p, .dark-mode h1, .dark-mode h2, .dark-mode h3 {
  color: #e0e0e0 !important;
}

/* Toggle switch para modo oscuro */
.toggle-dark { position:relative; display:inline-block; width:44px; height:24px; }
.toggle-dark input { opacity:0; width:0; height:0; }
.slider { position:absolute; cursor:pointer; top:0; left:0; right:0; bottom:0;
  background:#666; transition:.4s; border-radius:24px; }
.slider:before { position:absolute; content:""; height:18px; width:18px; left:3px; bottom:3px;
  background:#fff; transition:.4s; border-radius:50%; }
input:checked + .slider { background:#4CAF50; }
input:checked + .slider:before { transform:translateX(20px); }
</style>
""", unsafe_allow_html=True)


def hero(titulo, sub):
    st.markdown(f'<div class="hero"><h1>{titulo}</h1><p>{sub}</p></div>', unsafe_allow_html=True)


# ----------------------------------------------------------------------------
# ESTADO
# ----------------------------------------------------------------------------
ss = st.session_state
if "cfg" not in ss:
    ss.cfg = database.obtener_config_completa()
if "usuario" not in ss:
    ss.usuario = None
if "rol" not in ss:
    ss.rol = None
ss.setdefault("registros", None)
ss.setdefault("archivo_id", None)
ss.setdefault("res", None)
ss.setdefault("excel", None)
ss.setdefault("excel_resumen", None)
ss.setdefault("excel_detalle", None)
ss.setdefault("pdf_resumen", None)
ss.setdefault("forzar_cambio_password", False)
ss.setdefault("ed_ver", 0)
ss.setdefault("dark_mode", False)
if "ultima_actividad" not in ss:
    ss.ultima_actividad = datetime.now()
cfg = ss.cfg

# Aplicar modo oscuro/claro mediante JS en el body
_dm = "true" if ss.dark_mode else "false"
st.html(
    f"<script>document.body.classList.toggle('dark-mode', {_dm});</script>"
)

# ---------------------------------------------------------------------------
# VERIFICACIÓN DE EXPIRACIÓN DE SESIÓN POR INACTIVIDAD
# ---------------------------------------------------------------------------
SESION_TIMEOUT_MIN = 30
if ss.usuario is not None:
    ahora = datetime.now()
    try:
        ultima = ss.ultima_actividad
        if isinstance(ultima, datetime):
            diff_min = (ahora - ultima).total_seconds() / 60.0
            if diff_min > SESION_TIMEOUT_MIN:
                ss.usuario = None
                ss.rol = None
                st.warning("Sesión expirada por inactividad. Inicie sesión nuevamente.")
                st.rerun()
    except Exception:
        pass
    # Actualizar marca de actividad si la sesión sigue válida
    ss.ultima_actividad = ahora

# ---------------------------------------------------------------------------
# PANTALLA DE LOGIN (solo si no hay usuario autenticado)
# ---------------------------------------------------------------------------
if ss.usuario is None:
    st.markdown(
        """
        <style>
        /* Tarjeta: mismo gradiente que tu .login-card */
        .st-key-login_card {
            background: linear-gradient(
                115deg,
                #0e2a38 0%,
                #0e2a38 52%,
                #16354c 52.2%,
                #16354c 100%
            );
            border-radius: 20px;
            padding: 40px 32px 32px 32px;
            box-shadow: 0 24px 48px rgba(0,0,0,0.55);
            border: 1px solid rgba(74, 144, 164, 0.35);
            margin-top: 8vh;
            animation: fadeUp .55s ease-out;
        }

        /* Textos en claro para que se lean sobre la tarjeta oscura */
        .login-icon  { font-size: 56px; text-align: center; line-height: 1; margin-bottom: 10px; }
        .login-title { font-size: 28px; font-weight: 800; color: #e0e0e0; text-align: center; margin: 0 0 6px 0; }
        .login-sub   { color: #b0c4de; font-size: 14px; text-align: center; margin-bottom: 24px; }

        /* Etiquetas y campos adaptados al fondo oscuro */
        .st-key-login_card [data-testid="stWidgetLabel"] p,
        .st-key-login_card label { color: #e0e0e0 !important; }
        .st-key-login_card div[data-baseweb="input"] {
            background: #16354c; border-radius: 10px;
            border: 1px solid #4a90a4 !important;
        }
        .st-key-login_card div[data-baseweb="input"] input { color: #e0e0e0; }
        .st-key-login_card div[data-baseweb="input"] input::placeholder { color: #8a8299; }
        .st-key-login_card [data-testid="stTextInputRootElement"] svg { fill: #b0c4de; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    col_izq, col_centro, col_der = st.columns([1, 1.2, 1])
    with col_centro:
        with st.container(key="login_card"):
            st.markdown('<div class="login-icon">👤</div>', unsafe_allow_html=True)
            st.markdown('<div class="login-title">Iniciar sesión</div>', unsafe_allow_html=True)
            st.markdown('<div class="login-sub">Acceso al sistema de control de asistencia</div>', unsafe_allow_html=True)

            usuario_input = st.text_input("Usuario", key="login_usuario")
            password_input = st.text_input("Contraseña", type="password", key="login_password")

            if st.button("Ingresar", type="primary", use_container_width=True):
                rol = database.verificar_usuario(usuario_input, password_input)
                if rol is not None:
                    ss.usuario = usuario_input
                    ss.rol = rol
                    # Registrar movimiento de login
                    database.registrar_movimiento(usuario_input, "LOGIN", "Usuario inició sesión")
                    # Seguridad: si la cuenta aún usa la contraseña de fábrica, obligar a cambiarla
                    ss.forzar_cambio_password = database.usuario_usa_password_default(usuario_input)
                    st.rerun()
                else:
                    st.error("Usuario o contraseña incorrectos")
    st.stop()




# ---------------------------------------------------------------------------
# CAMBIO DE CONTRASEÑA OBLIGATORIO (cuenta que aún usa la contraseña de fábrica)
# ---------------------------------------------------------------------------
if ss.usuario is not None and ss.forzar_cambio_password:
    st.markdown(
        """
        <style>
        .st-key-login_card {
            background: linear-gradient(
                115deg,
                #0e2a38 0%,
                #0e2a38 52%,
                #16354c 52.2%,
                #16354c 100%
            );
            border-radius: 20px;
            padding: 40px 32px 32px 32px;
            box-shadow: 0 24px 48px rgba(0,0,0,0.55);
            border: 1px solid rgba(74, 144, 164, 0.35);
            margin-top: 8vh;
            animation: fadeUp .55s ease-out;
        }
        .login-icon  { font-size: 56px; text-align: center; line-height: 1; margin-bottom: 10px; }
        .login-title { font-size: 28px; font-weight: 800; color: #e0e0e0; text-align: center; margin: 0 0 6px 0; }
        .login-sub   { color: #b0c4de; font-size: 14px; text-align: center; margin-bottom: 24px; }
        .st-key-login_card [data-testid="stWidgetLabel"] p,
        .st-key-login_card label { color: #e0e0e0 !important; }
        .st-key-login_card div[data-baseweb="input"] {
            background: #16354c; border-radius: 10px;
            border: 1px solid #4a90a4 !important;
        }
        .st-key-login_card div[data-baseweb="input"] input { color: #e0e0e0; }
        .st-key-login_card div[data-baseweb="input"] input::placeholder { color: #8a8299; }
        </style>
        """,
        unsafe_allow_html=True,
    )
    _ci, _cc, _cd = st.columns([1, 1.2, 1])
    with _cc:
        with st.container(key="login_card"):
            st.markdown('<div class="login-icon">🔒</div>', unsafe_allow_html=True)
            st.markdown('<div class="login-title">Cambio de contraseña obligatorio</div>', unsafe_allow_html=True)
            st.markdown('<div class="login-sub">Tu cuenta todavía usa la contraseña de fábrica. Debes definir una nueva para continuar.</div>', unsafe_allow_html=True)
            st.info("La nueva contraseña debe tener al menos 8 caracteres y no puede ser la de fábrica.")
            nueva1 = st.text_input("Nueva contraseña", type="password", key="cambio_pass_1")
            nueva2 = st.text_input("Confirmar nueva contraseña", type="password", key="cambio_pass_2")
            _b1, _b2 = st.columns(2)
            if _b1.button("💾 Guardar contraseña", type="primary", use_container_width=True):
                if len(nueva1) < 8:
                    st.error("La contraseña debe tener al menos 8 caracteres.")
                elif nueva1 == database.PASSWORD_ADMIN_DEFAULT:
                    st.error("No puedes usar la contraseña de fábrica. Elige una diferente.")
                elif nueva1 != nueva2:
                    st.error("Las contraseñas no coinciden.")
                else:
                    database.resetear_password(ss.usuario, nueva1)
                    database.registrar_movimiento(ss.usuario, "CAMBIO_PASSWORD", f"Usuario cambió su propia contraseña")
                    ss.forzar_cambio_password = False
                    st.toast("✅ Contraseña actualizada correctamente", icon="✅")
                    st.rerun()
            if _b2.button("🚪 Cerrar sesión", use_container_width=True):
                database.registrar_movimiento(ss.usuario, "LOGOUT", "Usuario cerró sesión")
                ss.usuario = None
                ss.rol = None
                ss.forzar_cambio_password = False
                st.rerun()
    st.stop()


def guardar():
    database.guardar_config_completa(ss.cfg)
    database.registrar_movimiento(ss.usuario, "GUARDAR_CONFIG", "Guardó configuración completa del sistema")


def regenerar_descargas(res, cfg):
    """Genera una única vez todos los archivos descargables y los guarda en sesión.

    Evita regenerar Excel/PDF en cada rerender de Streamlit: solo se generan al
    procesar/reprocesar un reporte (o si falta alguno al renderizar).
    """
    ss.excel = motor.generar_excel(res, cfg)
    ss.excel_resumen = motor.generar_excel(res, cfg, solo_hoja="Resumen")
    ss.excel_detalle = motor.generar_excel(res, cfg, solo_hoja="Detalle")
    ss.pdf_resumen = motor.generar_pdf_resumen(res, cfg)


PEN_OPC = ["Heredar", "Sí", "No"]
RED_OPC = ["Heredar", "Exacto", "Media hora", "Hora completa"]
inv_pen = {v: k for k, v in motor.ETQ_PENAL.items()}
inv_red = {v: k for k, v in motor.ETQ_RED_PERSONA.items()}

# ----------------------------------------------------------------------------
# MENÚ LATERAL
# ----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🕒 AsisGo")
    st.caption("Soluciones Empresariales")
    st.caption(f"Usuario: {ss.usuario} ({ss.rol})")
    if ss.rol == "admin":
        PAGINAS = ["📥 Procesar reporte", "👥 Personal y áreas", "🧩 Reglas por área", "⚙️ Reglas generales", "👤 Usuarios",
                   "📊 Resumen gráfico", "📜 Historial de reportes", "📜 Historial de movimientos"]
    else:
        PAGINAS = ["📥 Procesar reporte", "📊 Resumen gráfico"]
    pagina = st.radio("Menú", PAGINAS, label_visibility="collapsed")
    st.divider()
    if ss.registros:
        st.success(f"Archivo cargado: {len(motor.personas_de(ss.registros))} personas")
    else:
        st.info("Aún no hay archivo cargado")
    st.caption(f"Áreas configuradas: {len(cfg['areas']) - 1}")
    st.divider()
    if st.button("🚪 Cerrar sesión", use_container_width=True):
        ss.usuario = None
        ss.rol = None
        st.rerun()



# ----------------------------------------------------------------------------
# PÁGINA 1: PROCESAR
# ----------------------------------------------------------------------------
def pagina_procesar():
    cfg = ss.cfg
    hero("Procesar reporte de asistencia",
         "Sube el .xlsx de ZKBio Zlink, aplica las reglas por área y descarga el Excel final.")
    archivo = st.file_uploader("Archivo exportado de Zlink (Primero y último)", type=["xlsx"])
    if archivo is not None:
        ident = (archivo.name, archivo.size)
        if ss.archivo_id != ident:
            try:
                ss.registros = motor.leer_zlink(archivo.getvalue())
                ss.archivo_id = ident
                ss.res = None
                ss.excel = None
            except Exception as e:
                ss.registros = None
                ss.archivo_id = None
                st.error(f"No se pudo leer el archivo: {e}")

    regs = ss.registros
    if not regs:
        st.markdown(
            '<div class="empty-state">'
            '<div class="icon">📥</div>'
            '<h3>Sin reporte cargado</h3>'
            '<p>Sube el archivo .xlsx exportado de ZKBio Zlink '
            '(reporte "Primero y último") para comenzar.</p>'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    # ---- Selector de rango de fechas
    st.markdown("**📅 Seleccionar rango de fechas a procesar**")
    c1, c2 = st.columns(2)
    # Rango por defecto: min y max fechas del archivo
    min_f = min(r["fecha"] for r in regs)
    max_f = max(r["fecha"] for r in regs)

    # Fechas persistentes por archivo (se recuerdan al cambiar de archivo y volver)
    ident = ss.archivo_id
    clave_inicio = f"rango_inicio_{ident[0]}_{ident[1]}"
    clave_fin = f"rango_fin_{ident[0]}_{ident[1]}"

    default_inicio = min_f
    default_fin = max_f
    if clave_inicio in ss and isinstance(ss[clave_inicio], date):
        if min_f <= ss[clave_inicio] <= max_f:
            default_inicio = ss[clave_inicio]
    if clave_fin in ss and isinstance(ss[clave_fin], date):
        if min_f <= ss[clave_fin] <= max_f:
            default_fin = ss[clave_fin]

    fecha_inicio = c1.date_input("Fecha inicial", value=default_inicio, min_value=min_f, max_value=max_f, key="proc_fecha_inicio")
    fecha_fin = c2.date_input("Fecha final", value=default_fin, min_value=min_f, max_value=max_f, key="proc_fecha_fin")

    # Guardar selección para persistencia
    ss[clave_inicio] = fecha_inicio
    ss[clave_fin] = fecha_fin

    # Aplicar filtro de rango (basado en fecha de ENTRADA)
    regs = [r for r in regs if fecha_inicio <= r["fecha"] <= fecha_fin]
    
    # Notificar si se filtraron registros
    if not regs:
        st.error("No hay registros en el rango de fechas seleccionado.")
        return

    pers = motor.personas_de(regs)
    fechas = [r["fecha"] for r in regs]
    sedes = sorted({p["sede"] for p in pers.values() if p["sede"]})
    sin_area = [pid for pid in pers
                if cfg["personal"].get(pid, {}).get("area", motor.SIN_AREA) in (motor.SIN_AREA, "")
                or cfg["personal"].get(pid, {}).get("area") not in cfg["areas"]]
    st.markdown(
        f'<span class="chip">📅 {min(fechas):%d/%m/%Y} – {max(fechas):%d/%m/%Y}</span>'
        f'<span class="chip">👤 {len(pers)} personas</span>'
        f'<span class="chip">📄 {len(regs)} filas</span>'
        f'<span class="chip">🏭 Sedes: {", ".join(sedes) or "—"}</span>',
        unsafe_allow_html=True)
    if sin_area:
        st.warning(f"{len(sin_area)} persona(s) están en «{motor.SIN_AREA}» y usarán las reglas estándar. "
                   "Asígnalas en **Personal y áreas**.")

    if st.button("⚡ Procesar asistencia", type="primary"):
        barra = st.empty()
        with barra.container():
            st.markdown('<div class="custom-progress"><div class="custom-progress-bar" id="prog"></div></div>', unsafe_allow_html=True)
            st.caption("Calculando jornadas, horas y auditoría…")
        try:
            with st.spinner("Procesando…"):
                # Cargar correcciones manuales guardadas en Neon para respetarlas al reprocesar
                correcciones_db = database.obtener_correcciones_horario(limite=1000)
                correcciones_dict = {}
                for c in correcciones_db:
                    from datetime import datetime as _dt
                    ent_t = _dt.strptime(c["entrada_corregida"], "%H:%M").time() if c["entrada_corregida"] else None
                    sal_t = _dt.strptime(c["salida_corregida"], "%H:%M").time() if c["salida_corregida"] else None
                    correcciones_dict[(c["pid"], c["fecha"])] = {"entrada": ent_t, "salida": sal_t}

                ss.res = motor.calcular(regs, cfg, correcciones_dict)
                regenerar_descargas(ss.res, cfg)
                # Guardar en historial de reportes procesados
                nombre_archivo = archivo.name if archivo is not None else "reporte_desconocido"
                estadisticas = {
                    "total_personas": len(ss.res["personas"]),
                    "total_turnos": len(ss.res["turnos"]),
                    "total_horas_normales": sum(t["normales"] for t in ss.res["turnos"]),
                    "total_horas_extras": sum(t["extras"] for t in ss.res["turnos"]),
                    "total_descuentos": sum(t["descuento"] for t in ss.res["turnos"]),
                    "total_incidencias": len(ss.res["incidencias"]),
                }
                database.guardar_reporte_procesado(
                    nombre_archivo,
                    ss.res.get("periodo", ""),
                    estadisticas,
                )
                database.registrar_movimiento(ss.usuario, "PROCESAR_REPORTE", f"Procesó reporte '{nombre_archivo}' - período: {ss.res.get('periodo', '')}")
            barra.empty()
            st.toast("✅ Reporte procesado correctamente", icon="✅")
        except Exception as e:
            barra.empty()
            st.error(f"❌ Error al procesar el reporte: {e}")
            ss.res = None
            ss.excel = None

    # --- Ajuste de días de descanso por trabajador (solo este reporte) ---
    if "expander_descanso" not in ss:
        ss.expander_descanso = True
    with st.expander("🕒 Ajustar días de descanso por trabajador (solo este reporte)", expanded=ss.expander_descanso):
        st.caption("Cambia el d\xcc\x81a de descanso de los trabajadores que aparecen en el archivo Zlink. Los cambios se aplican a este reporte. Si presionas \u00abGuardar y aplicar\u00bb, quedan guardados permanentemente en la base de datos.")

        turnos = (ss.res or {}).get("turnos", [])
        trabajadores = {}
        for t in turnos:
            pid = t["id"]
            if pid not in trabajadores:
                trabajadores[pid] = {
                    "nombre": t.get("nombre", pid),
                    "sede": t.get("sede", ""),
                    "area": t.get("area", ""),
                    "dia_actual": cfg["personal"].get(pid, {}).get("dia_descanso", "Domingo"),
                }

        if not trabajadores:
            st.info("No hay trabajadores en el reporte para ajustar.")
            return
        else:
            # Inicializar excepciones en session_state
            if "exc_descanso" not in ss:
                ss.exc_descanso = {}  # {pid: {fecha_str: "laboral"|"descanso"}}

            # (Sección de forzar días laborales removida por solicitud del usuario)
            areas_rep = sorted({t.get("area", "") for t in turnos if t.get("area")})
            col_f1, col_f2 = st.columns([2, 3])
            with col_f1:
                area_sel = st.selectbox(
                    "Filtrar por área",
                    ["Todas las áreas"] + areas_rep,
                    key="desc_filtro_area",
                )
            with col_f2:
                nombre_sel = st.text_input(
                    "Buscar trabajador (nombre o ID)",
                    key="desc_filtro_nombre",
                    placeholder="Escribe nombre o ID…",
                )

            # Aplicar filtros
            trabajadores_filtrados = {}
            for pid, info in trabajadores.items():
                if area_sel != "Todas las áreas" and info["area"] != area_sel:
                    continue
                if nombre_sel and nombre_sel.lower() not in (info["nombre"] + " " + pid).lower():
                    continue
                trabajadores_filtrados[pid] = info

            nuevos_dias = {}
            if not trabajadores_filtrados:
                st.info("No hay trabajadores que coincidan con los filtros seleccionados.")
            else:
                st.caption(f"{len(trabajadores_filtrados)} trabajador(es) mostrado(s) de {len(trabajadores)}")

                DIAS_OPCIONES = ["Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Rotativo"]

                cols = st.columns([1, 3, 2, 2, 2])
                cols[0].markdown("**ID**")
                cols[1].markdown("**Trabajador**")
                cols[2].markdown("**Área**")
                cols[3].markdown("**Día actual**")
                cols[4].markdown("**Nuevo día**")

                for pid, info in sorted(trabajadores_filtrados.items(), key=lambda x: x[1]["nombre"]):
                    with st.container(border=True):
                        c = st.columns([1, 3, 2, 2, 2])
                        c[0].write(pid)
                        c[1].write(info["nombre"])
                        c[2].write(info["area"])
                        c[3].write(info["dia_actual"])
                        idx = DIAS_OPCIONES.index(info["dia_actual"]) if info["dia_actual"] in DIAS_OPCIONES else 0
                        nuevo = c[4].selectbox(
                            "Día descanso",
                            DIAS_OPCIONES,
                            index=idx,
                            key=f"desc_{pid}",
                            label_visibility="collapsed",
                        )
                        if nuevo != info["dia_actual"]:
                            nuevos_dias[pid] = nuevo

                        # --- Excepciones de fecha para este trabajador ---
                        exc_pid = ss.exc_descanso.get(pid, {})
                        if exc_pid:
                            with st.expander(f"⚠️ Excepciones de fecha para {info['nombre']} ({pid})", expanded=False):
                                for fecha_str, tipo in sorted(exc_pid.items()):
                                    ef1, ef2, ef3 = st.columns([2, 2, 1])
                                    ef1.write(fecha_str)
                                    ef2.write("Forzar: " + ("LABORAL" if tipo == "laboral" else "DESCANSO"))
                                    if ef3.button("✕", key=f"rem_exc_{pid}_{fecha_str.replace('-', '_')}"):
                                        del ss.exc_descanso[pid][fecha_str]
                                        if not ss.exc_descanso[pid]:
                                            del ss.exc_descanso[pid]
                                        st.rerun()

                        # Formulario para agregar excepción
                        fechas_pid = sorted({t["entrada"].date().isoformat() for t in turnos if t["id"] == pid})
                        if fechas_pid:
                            ef1, ef2, ef3 = st.columns([2, 2, 1])
                            fecha_sel = ef1.selectbox(
                                "Fecha",
                                fechas_pid,
                                key=f"exc_fecha_{pid}",
                                label_visibility="collapsed",
                            )
                            tipo_sel = ef2.selectbox(
                                "Tipo",
                                ["laboral", "descanso"],
                                format_func=lambda x: "LABORAL (no es descanso)" if x == "laboral" else "DESCANSO (trabajado)",
                                key=f"exc_tipo_{pid}",
                                label_visibility="collapsed",
                            )
                            if ef3.button("Agregar excepción", key=f"add_exc_{pid}"):
                                ss.exc_descanso.setdefault(pid, {})[fecha_sel] = tipo_sel
                                st.rerun()

            hay_cambios = bool(nuevos_dias) or bool(ss.exc_descanso)
            if hay_cambios:
                st.warning("Esto guardará los cambios en la base de datos y los aplicará a este reporte.")
                if st.button("💾 Guardar y aplicar cambios de descanso", type="primary"):
                    # Copia completa de cfg para guardar en BD
                    cfg_ajustado = {
                        "general": dict(cfg["general"]),
                        "areas": {k: dict(v) for k, v in cfg["areas"].items()},
                        "personal": {pid: dict(p) for pid, p in cfg["personal"].items()},
                        "feriados_locales": list(cfg.get("feriados_locales", [])),
                        "excepciones_descanso": {pid: dict(d) for pid, d in ss.exc_descanso.items()},
                    }
                    for pid, nuevo_dia in nuevos_dias.items():
                        if pid in cfg_ajustado["personal"]:
                            cfg_ajustado["personal"][pid]["dia_descanso"] = nuevo_dia
                    # Guardar en BD
                    database.guardar_config_completa(cfg_ajustado)
                    database.registrar_movimiento(ss.usuario, "AJUSTAR_DESCANSO", "Ajustó días de descanso y excepciones de trabajadores")
                    # Actualizar cfg en sesión
                    ss.cfg = cfg_ajustado
                    cfg = ss.cfg
                    with st.spinner("Guardando y recalculando…"):
                        ss.res = motor.calcular(regs, cfg_ajustado)
                        regenerar_descargas(ss.res, cfg_ajustado)
                    res = ss.res
                    st.toast("✅ Cambios guardados en la BD y aplicados", icon="✅")
                    st.rerun()

    res = ss.res
    if not res:
        return

    comp = len(res["turnos"])
    ext = sum(t["extras"] for t in res["turnos"])
    inc = len(res["incidencias"])

    # --- Vista previa rápida ---
    resumen_df = pd.DataFrame(motor.tabla_resumen(res))
    with st.expander("👀 Vista previa del reporte", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Trabajadores", len(res["personas"]))
        c2.metric("Turnos completos", comp)
        c3.metric("Horas extras totales", motor.min_a_hhmm(ext))
        c4.metric("Marcaciones incompletas", inc)

        if not resumen_df.empty:
            st.markdown("**Resumen rápido por área:**")
            vista = resumen_df.groupby("Área").agg(
                Trabajadores=("ID", "count"),
                Turnos=("Turnos completos", "sum"),
                Horas_Extras=("Horas extras", lambda x: motor.min_a_hhmm(sum(motor.minutos_de(v) for v in x))),
            ).reset_index()
            st.dataframe(vista, hide_index=True, use_container_width=True)

    st.divider()

    # --- Botones de descarga ---
    st.markdown("### ⬇️ Descargar reporte")
    # Los archivos ya se generaron al procesar; solo se regeneran si falta alguno.
    if ss.excel is None:
        regenerar_descargas(res, cfg)
    d1, d2, d3, d4 = st.columns(4)

    # Excel completo
    with d1:
        st.download_button(
            "📊 Excel Completo",
            data=ss.excel,
            file_name=f"Reporte_asistencia_{fecha_inicio:%Y%m%d}-{fecha_fin:%Y%m%d}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    # Solo Resumen (Excel)
    with d2:
        st.download_button(
            "📋 Solo Resumen",
            data=ss.excel_resumen,
            file_name=f"Resumen_por_Area_{fecha_inicio:%Y%m%d}-{fecha_fin:%Y%m%d}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    # Solo Detalle (Excel)
    with d3:
        st.download_button(
            "📄 Solo Detalle",
            data=ss.excel_detalle,
            file_name=f"Detalle_Diario_{fecha_inicio:%Y%m%d}-{fecha_fin:%Y%m%d}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    # PDF
    with d4:
        st.download_button(
            "📄 PDF Resumen",
            data=ss.pdf_resumen,
            file_name=f"Reporte_asistencia_{fecha_inicio:%Y%m%d}-{fecha_fin:%Y%m%d}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )

    # --- Descargas CSV ---
    c5, c6, c7 = st.columns(3)
    with c5:
        st.download_button(
            "📄 CSV Resumen",
            data=motor.generar_csv_resumen(res, cfg),
            file_name=f"Resumen_{fecha_inicio:%Y%m%d}-{fecha_fin:%Y%m%d}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with c6:
        st.download_button(
            "📄 CSV Detalle",
            data=motor.generar_csv_detalle(res, cfg),
            file_name=f"Detalle_{fecha_inicio:%Y%m%d}-{fecha_fin:%Y%m%d}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with c7:
        carpeta_descargas = os.path.join(os.environ.get("USERPROFILE", os.path.expanduser("~")), "Downloads", "AsisGo")
        if st.button("📂 Abrir carpeta de descargas", use_container_width=True):
            if os.path.exists(carpeta_descargas):
                os.startfile(carpeta_descargas)
            else:
                st.info("La carpeta de descargas aún no se ha creado.")

    areas_pres = [a for a in res["orden_areas"] if any(p["area"] == a for p in res["personas"].values())]
    filtro = st.multiselect("Filtrar por área", areas_pres, default=[])
    buscar = st.text_input("Buscar trabajador", "")

    def filtra(df):
        if df.empty:
            return df
        if filtro:
            df = df[df["Área"].isin(filtro)]
        if buscar.strip():
            df = df[df["Trabajador"].str.contains(buscar.strip(), case=False, na=False)]
        return df

    t1, t2, t3, t4 = st.tabs(["📋 Detalle diario", "📊 Resumen por trabajador",
                              "🔎 Auditoría de marcaciones", "⚠️ Incidencias"])
    with t1:
        st.dataframe(filtra(pd.DataFrame(motor.tabla_detalle(res))), hide_index=True)

    # --- Sección de corrección manual de horarios ---
    st.divider()
    st.markdown("### ✏️ Corregir horario de un turno (manual)")
    st.caption("Solo para casos especiales (turnos partidos, nocturnos, etc.). La corrección se guarda en la base de datos y se recalcula automáticamente.")

    if res and res.get("turnos"):
        modo_corr = st.radio(
            "Modo de corrección",
            ["Editar turno existente", "Crear entrada manual (día sin marca en Zlink)"],
            horizontal=True,
            key="modo_corr",
        )

        if modo_corr == "Editar turno existente":
            # Construir lista de turnos editables: turnos con marca + correcciones manuales (incluye días no laborables)
            from datetime import datetime as _dt

            def _corr_dict(corrs):
                d = {}
                for c in corrs:
                    ent_t = _dt.strptime(c["entrada_corregida"], "%H:%M").time() if c["entrada_corregida"] else None
                    sal_t = _dt.strptime(c["salida_corregida"], "%H:%M").time() if c["salida_corregida"] else None
                    d[(c["pid"], c["fecha"])] = {"entrada": ent_t, "salida": sal_t}
                return d

            correcciones_db = database.obtener_correcciones_horario(limite=1000)
            corr_map = {(c["pid"], str(c["fecha"])): c for c in correcciones_db}

            opciones_corr = []  # (label, kind, sel_id, fecha_str, pid)
            seen = set()
            corr_dates = set(corr_map.keys())
            turno_map = {}
            for t in res["turnos"]:
                if t["entrada"] is not None:
                    turno_map[(t["id"], t["entrada"].date().isoformat())] = t
            for (pid, fecha_str), c in corr_map.items():
                key = ("corr", c["id"], fecha_str, pid)
                t = turno_map.get((pid, fecha_str))
                if t is not None:
                    label = f'{t["nombre"]} - {t["entrada"].strftime("%d/%m/%Y %H:%M")} a {t["salida"].strftime("%H:%M")} ({t["area"]})'
                else:
                    pinfo = cfg["personal"].get(pid, {})
                    nombre = pinfo.get("nombre", pid)
                    label = f'{nombre} - {fecha_str[8:10]}/{fecha_str[5:7]}/{fecha_str[:4]} (manual {c.get("entrada_corregida") or "--:--"} a {c.get("salida_corregida") or "--:--"})'
                opciones_corr.append((label, key))
                seen.add(key)
            for t in res["turnos"]:
                if t["entrada"] is not None:
                    fecha_str = t["entrada"].date().isoformat()
                    if (t["id"], fecha_str) in corr_dates:
                        continue
                    key = ("turno", t["id"], fecha_str, t["id"])
                    if key in seen:
                        continue
                    label = f'{t["nombre"]} - {t["entrada"].strftime("%d/%m/%Y %H:%M")} a {t["salida"].strftime("%H:%M")} ({t["area"]})'
                    opciones_corr.append((label, key))
                    seen.add(key)

            if opciones_corr:
                col_c1, col_c2, col_c3, col_c4 = st.columns([3, 2, 2, 2])
                with col_c1:
                    sel_corr = st.selectbox("Seleccionar turno a corregir", [o[0] for o in opciones_corr], key="sel_corr_turno")

                sel_data = next((o for o in opciones_corr if o[0] == sel_corr), None)

                if sel_data:
                    kind, sel_id, fecha_str, pid_sel = sel_data[1]
                    if kind == "turno":
                        ent_actual = next(t["entrada"].time() for t in res["turnos"] if t["id"] == sel_id and t["entrada"] and t["entrada"].date().isoformat() == fecha_str)
                        sal_actual = next(t["salida"].time() for t in res["turnos"] if t["id"] == sel_id and t["entrada"] and t["entrada"].date().isoformat() == fecha_str)
                    else:
                        c = corr_map.get((pid_sel, fecha_str))
                        ent_actual = _dt.strptime(c["entrada_corregida"], "%H:%M").time() if c["entrada_corregida"] else time(8, 0)
                        sal_actual = _dt.strptime(c["salida_corregida"], "%H:%M").time() if c["salida_corregida"] else time(17, 0)

                    with col_c2:
                        nueva_ent = st.time_input("Entrada", value=ent_actual, key="corr_ent")
                    with col_c3:
                        nueva_sal = st.time_input("Salida", value=sal_actual, key="corr_sal")
                    with col_c4:
                        motivo_corr = st.text_input("Motivo", key="corr_motivo", placeholder="Ej.: turno partido")

                    col_s1, col_s2 = st.columns([3, 1])
                    with col_s1:
                        if st.button("💾 Guardar corrección", key="btn_guardar_corr"):
                            database.guardar_correccion_horario(pid_sel, fecha_str, nueva_ent, nueva_sal, usuario=ss.usuario, motivo=motivo_corr)
                            database.registrar_movimiento(ss.usuario, "CORREGIR_HORARIO", f"Corrigió horario de {pid_sel} el {fecha_str}: {motivo_corr}")
                            ss.res = motor.calcular(regs, ss.cfg, _corr_dict(database.obtener_correcciones_horario(limite=1000)))
                            regenerar_descargas(ss.res, ss.cfg)
                            st.toast("✅ Corrección guardada y recalculado", icon="✅")
                            st.rerun()
                    with col_s2:
                        if st.button("🗑️ Eliminar", key="btn_eliminar_corr", type="secondary"):
                            c_del = corr_map.get((pid_sel, fecha_str))
                            if c_del is not None:
                                database.eliminar_correccion_horario(c_del["id"])
                            database.registrar_movimiento(ss.usuario, "ELIMINAR_CORRECCION", f"Eliminó turno/corrección de {pid_sel} el {fecha_str}")
                            ss.res = motor.calcular(regs, ss.cfg, _corr_dict(database.obtener_correcciones_horario(limite=1000)))
                            regenerar_descargas(ss.res, ss.cfg)
                            st.toast("✅ Eliminado y recalculado", icon="✅")
                            st.rerun()

        else:
            # Crear entrada manual para día sin marca en Zlink
            st.caption("Usa esto cuando el trabajador sí trabajó ese día pero el biometrico no capturó la marca.")
            col_m1, col_m2, col_m3, col_m4 = st.columns([2, 2, 2, 2])
            with col_m1:
                todos_pids = sorted(set(list(cfg["personal"].keys()) + list(res.get("personas", {}).keys())))
                pid_opts = {pid: f"{cfg['personal'].get(pid, {}).get('nombre', pid)} ({pid})" for pid in todos_pids}
                pid_sel_m = st.selectbox("Trabajador", options=list(pid_opts.keys()), format_func=lambda x: pid_opts[x], key="pid_manual")
            with col_m2:
                fecha_manual = st.date_input("Fecha", key="fecha_manual")
            with col_m3:
                ent_manual = st.time_input("Entrada", value=time(8, 0), key="ent_manual")
            with col_m4:
                sal_manual = st.time_input("Salida", value=time(17, 0), key="sal_manual")
            motivo_manual = st.text_input("Motivo", key="motivo_manual", placeholder="Ej.: biometrico no capturo")

            if st.button("💾 Crear entrada manual", key="btn_crear_manual"):
                database.guardar_correccion_horario(
                    pid_sel_m, fecha_manual, ent_manual, sal_manual,
                    usuario=ss.usuario, motivo=motivo_manual
                )
                database.registrar_movimiento(ss.usuario, "CREAR_ENTRADA_MANUAL", f"Creó entrada manual para {pid_sel_m} el {fecha_manual}: {motivo_manual}")
                # Recalcular con correcciones
                correcciones_db = database.obtener_correcciones_horario(limite=1000)
                correcciones_dict = {}
                for c in correcciones_db:
                    from datetime import datetime as _dt
                    ent_t = _dt.strptime(c["entrada_corregida"], "%H:%M").time() if c["entrada_corregida"] else None
                    sal_t = _dt.strptime(c["salida_corregida"], "%H:%M").time() if c["salida_corregida"] else None
                    correcciones_dict[(c["pid"], c["fecha"])] = {"entrada": ent_t, "salida": sal_t}
                ss.res = motor.calcular(regs, ss.cfg, correcciones_dict)
                regenerar_descargas(ss.res, ss.cfg)
                st.toast("✅ Entrada manual creada y recalculado", icon="✅")
                st.rerun()

    with t2:
        st.dataframe(filtra(resumen_df), hide_index=True)
    with t3:
        df = filtra(pd.DataFrame(motor.tabla_auditoria(res)))
        if not df.empty:
            ok = int((df["Estado"] == "✔ Completo").sum())
            a, b = st.columns(2)
            a.metric("✔ Marcaron completo", ok)
            b.metric("⚠ Con incidencias", len(df) - ok)
        st.dataframe(df, hide_index=True)
    with t4:
        st.caption("«Solo entrada / Solo salida» es una estimación: el reporte de Zlink solo trae la "
                   "primera y última marcación del día, así que se deduce según el horario habitual de cada persona.")
        st.dataframe(filtra(pd.DataFrame(motor.tabla_incidencias(res))), hide_index=True)


# ----------------------------------------------------------------------------
# PÁGINA 2: PERSONAL Y ÁREAS
# ----------------------------------------------------------------------------
def filas_personal():
    """Une las personas del archivo con lo guardado en la configuración."""
    filas = {}
    for pid, p in cfg["personal"].items():
        filas[pid] = {"id": pid, "nombre": p.get("nombre", ""), "sede": p.get("sede", "")}
    if ss.registros:
        for pid, p in motor.personas_de(ss.registros).items():
            filas[pid] = {"id": pid, "nombre": p["nombre"], "sede": p["sede"]}
    for pid, f in filas.items():
        g = cfg["personal"].get(pid, {})
        area = g.get("area", motor.SIN_AREA)
        f["area"] = area if area in cfg["areas"] else motor.SIN_AREA
        f["penalizacion"] = g.get("penalizacion", "heredar")
        f["redondeo"] = g.get("redondeo", "heredar")
        f["dia_descanso"] = g.get("dia_descanso", "Domingo")
    return sorted(filas.values(), key=lambda f: (f["sede"], f["nombre"].lower()))


def pagina_personal():
    if ss.rol != "admin":
        st.error("🚫 Acceso denegado: esta función es solo para administradores.")
        return
    hero("Personal y áreas",
         "Zlink solo trae la sede (Planta, Mixco, Aglo…). Aquí asignas a cada persona su área real "
         "(Descarga, Lavado de bandeja, Picking…) y, si hace falta, reglas propias.")
    filas = filas_personal()
    if not filas:
        st.info("Sube primero un archivo en «Procesar reporte» para ver al personal.")
        return

    # ---- gestión rápida de áreas
    with st.container(border=True):
        st.markdown("**Áreas disponibles**")
        c1, c2 = st.columns([3, 1])
        nueva = c1.text_input("Nueva área", placeholder="Ej.: Despacho", label_visibility="collapsed")
        if c2.button("➕ Agregar área"):
            n = nueva.strip()
            if n and n not in cfg["areas"]:
                cfg["areas"][n] = dict(motor.REGLAS_AREA_DEFECTO)
                guardar()
                database.registrar_movimiento(ss.usuario, "CREAR_AREA", f"Creó el área '{n}'")
                st.rerun()
        st.markdown("".join(f'<span class="chip">{a}</span>' for a in cfg["areas"]), unsafe_allow_html=True)

    areas = list(cfg["areas"].keys())

    # ---- Renombrar área
    with st.container(border=True):
        st.markdown("**Renombrar área**")
        cr1, cr2, cr3 = st.columns([2, 3, 1])
        area_a_renombrar = cr1.selectbox("Área a renombrar", areas, key="sel_area_renombrar")
        nuevo_nombre_area = cr2.text_input("Nuevo nombre", key="txt_nuevo_nombre_area", placeholder="Ej.: Almacén")
        if cr3.button("📝 Renombrar", key="btn_renombrar_area"):
            nn = nuevo_nombre_area.strip()
            if not nn:
                st.warning("Escribe un nombre válido.")
            elif nn == area_a_renombrar:
                st.info("El nombre es igual al actual.")
            elif nn in cfg["areas"]:
                st.error("Ese nombre de área ya existe.")
            else:
                reglas = cfg["areas"].pop(area_a_renombrar)
                cfg["areas"][nn] = reglas
                for pid, p in cfg["personal"].items():
                    if p.get("area") == area_a_renombrar:
                        p["area"] = nn
                guardar()
                database.registrar_movimiento(ss.usuario, "RENOMBRAR_AREA", f"Renombró área '{area_a_renombrar}' a '{nn}'")
                st.success(f"Área renombrada a «{nn}».")
                st.rerun()

    sedes = sorted({f["sede"] for f in filas if f["sede"]})

    # ---- filtros y asignación masiva
    with st.container(border=True):
        st.markdown("**Asignación rápida masiva**")
        c1, c2 = st.columns(2)
        f_sede = c1.multiselect("Sede (Zlink)", sedes)
        f_txt = c2.text_input("Nombre contiene")

        vis = [f for f in filas if (not f_sede or f["sede"] in f_sede)
               and (not f_txt.strip() or f_txt.strip().lower() in f["nombre"].lower())]

        st.caption(f"Filtro actual: **{len(vis)}** persona(s) seleccionada(s).")

        ca, cb = st.columns(2)
        destino = ca.selectbox("Asignar a área", areas, key="sel_area_masiva")
        if ca.button(f"⚡ Aplicar área «{destino}» a los {len(vis)} filtrados"):
            for f in vis:
                g = cfg["personal"].setdefault(f["id"], {})
                g.update({"nombre": f["nombre"], "sede": f["sede"], "area": destino})
                g.setdefault("penalizacion", "heredar")
                g.setdefault("redondeo", "heredar")
                g.setdefault("dia_descanso", "Domingo")
            guardar()
            ss.ed_ver += 1
            st.success(f"Área actualizada para {len(vis)} personas.")
            st.rerun()

        destino_desc = cb.selectbox("Asignar día de descanso", DIAS_DESCANSO, key="sel_descanso_masivo")
        if cb.button(f"⚡ Aplicar día de descanso «{destino_desc}» a los {len(vis)} filtrados"):
            for f in vis:
                g = cfg["personal"].setdefault(f["id"], {})
                g.update({"nombre": f["nombre"], "sede": f["sede"]})
                if "area" not in g:
                    g["area"] = f["area"]
                g.setdefault("penalizacion", "heredar")
                g.setdefault("redondeo", "heredar")
                g["dia_descanso"] = destino_desc
            guardar()
            ss.ed_ver += 1
            st.success(f"Día de descanso actualizado para {len(vis)} personas.")
            st.rerun()

    # ---- tabla editable
    df = pd.DataFrame([{
        "ID": f["id"], "Nombre": f["nombre"], "Sede (Zlink)": f["sede"], "Área": f["area"],
        "Día Descanso": f["dia_descanso"],
        "Penalización": motor.ETQ_PENAL[f["penalizacion"]],
        "Redondeo": motor.ETQ_RED_PERSONA[f["redondeo"]],
        "Desc. Comida (min)": int(f.get("desc_comida_min", 0)),
    } for f in vis])
    st.caption("«Penalización» y «Redondeo» en *Heredar* usan la regla del área. "
               "Cámbialos solo para quienes sean la excepción. «Desc. Comida (min)» son los minutos "
               "que se le restan al turno por comida (ej. 60 = una hora). Guarda antes de cambiar los filtros.")
    editado = st.data_editor(
        df, hide_index=True, num_rows="fixed", disabled=["ID", "Nombre", "Sede (Zlink)"],
        key=f"editor_{ss.ed_ver}_{'-'.join(f_sede)}_{f_txt}",
        column_config={
            "Área": st.column_config.SelectboxColumn("Área", options=areas, required=True),
            "Penalización": st.column_config.SelectboxColumn("Penalización", options=PEN_OPC, required=True),
            "Redondeo": st.column_config.SelectboxColumn("Redondeo", options=RED_OPC, required=True),
            "Día Descanso": st.column_config.SelectboxColumn("Día Descanso", options=DIAS_DESCANSO, required=True),
            "Desc. Comida (min)": st.column_config.NumberColumn("Desc. Comida (min)", min_value=0, max_value=480, step=15, required=True),
        })
    if st.button("💾 Guardar asignaciones", type="primary"):
        for _, r in editado.iterrows():
            pid = str(r["ID"])
            g = cfg["personal"].setdefault(pid, {})
            g.update({
                "nombre": r["Nombre"], "sede": r["Sede (Zlink)"], "area": r["Área"],
                "penalizacion": inv_pen.get(r["Penalización"], "heredar"),
                "redondeo": inv_red.get(r["Redondeo"], "heredar"),
                "dia_descanso": r["Día Descanso"],
                "desc_comida_min": int(r["Desc. Comida (min)"]),
            })
            # Guardar descuento de comida directamente en la BD para que persista
            database.guardar_desc_comida(pid, int(r["Desc. Comida (min)"]))
        guardar()
        ss.res = None
        ss.excel = None
        st.success("Asignaciones guardadas. Vuelve a procesar el reporte para ver los cambios.")

    # ---- eliminar persona individualmente
    with st.expander("🗑️ Eliminar una persona de la configuración"):
        ids_personas = sorted(cfg["personal"].keys(),
                              key=lambda pid: cfg["personal"][pid].get("nombre", "").lower())
        if ids_personas:
            pid_eliminar = st.selectbox(
                "Seleccionar persona a eliminar",
                ids_personas,
                format_func=lambda pid: f"{pid} - {cfg['personal'][pid].get('nombre','')} "
                                        f"({cfg['personal'][pid].get('area', motor.SIN_AREA)})",
                key="eliminar_persona_select",
            )
            if st.button("Confirmar eliminación", type="secondary", key="btn_eliminar_persona"):
                nombre_eliminado = cfg["personal"].pop(pid_eliminar, {}).get("nombre", pid_eliminar)
                guardar()
                ss.res = None
                ss.excel = None
                st.success(f"Se eliminó a {nombre_eliminado} de la configuración.")
                st.rerun()
        else:
            st.info("No hay personas registradas en la configuración.")

    # ---- plantilla Excel
    with st.container(border=True):
        st.markdown("**Asignar desde Excel** (útil para muchas personas)")
        c1, c2 = st.columns(2)
        c1.download_button("⬇️ Descargar plantilla de personal", data=motor.plantilla_personal(filas, cfg),
                           file_name="plantilla_personal.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        sub = c2.file_uploader("Subir plantilla llena", type=["xlsx"], key="plantilla")
        if sub is not None and st.button("Importar plantilla"):
            try:
                datos = motor.leer_plantilla_personal(sub.getvalue())
                nuevas = 0
                for pid, d in datos.items():
                    if d["area"] not in cfg["areas"]:
                        cfg["areas"][d["area"]] = dict(motor.REGLAS_AREA_DEFECTO)
                        nuevas += 1
                    g = cfg["personal"].setdefault(pid, {})
                    g.update(d)
                guardar()
                ss.ed_ver += 1
                ss.res = None
                ss.excel = None
                st.success(f"{len(datos)} personas importadas" + (f" y {nuevas} área(s) nueva(s)." if nuevas else "."))
                st.rerun()
            except Exception as e:
                st.error(f"No se pudo importar: {e}")


# ----------------------------------------------------------------------------
# PÁGINA 3: REGLAS POR ÁREA
# ----------------------------------------------------------------------------
def pagina_reglas_area():
    if ss.rol != "admin":
        st.error("🚫 Acceso denegado: esta función es solo para administradores.")
        return
    hero("Reglas por área",
         "Define la base de cada jornada, el redondeo y la penalización por tardanza de cada área.")
    areas = list(cfg["areas"].keys())
    cuenta = {}
    for p in cfg["personal"].values():
        cuenta[p.get("area", motor.SIN_AREA)] = cuenta.get(p.get("area", motor.SIN_AREA), 0) + 1

    # resumen en tarjetas
    cols = st.columns(min(3, len(areas)))
    for i, a in enumerate(areas):
        r = cfg["areas"][a]
        with cols[i % len(cols)].container(border=True):
            st.markdown(f"**{a}**")
            st.caption(f"Diurna {r['base_diurna']} · Mixta {r['base_mixta']} · Nocturna {r['base_nocturna']}")
            st.caption(f"{motor.ETQ_REDONDEO[r['redondeo']]}"
                       f"{' (' + ('al más cercano' if r['redondeo_dir'] == 'cercano' else 'hacia abajo') + ')' if r['redondeo'] != 'exacto' else ''}")
            st.caption(("Penaliza tardanza: " + f"-{r['descuento_min']} min si llega > {r['tolerancia_min']} min tarde")
                       if r["penalizacion"] else "Sin penalización por tardanza")
            st.caption(f"👥 {cuenta.get(a, 0)} asignados")

    st.divider()
    sel = st.selectbox("Editar área", areas)
    r = cfg["areas"][sel]
    with st.container(border=True):
        st.markdown(f"### {sel}")
        c1, c2, c3 = st.columns(3)
        bd = c1.text_input("Base Diurna (HH:MM)", r["base_diurna"], help="Ej.: 08:00 o 07:20")
        bm = c2.text_input("Base Mixta (HH:MM)", r["base_mixta"])
        bn = c3.text_input("Base Nocturna (HH:MM)", r["base_nocturna"])

        c1, c2 = st.columns(2)
        modos = list(motor.ETQ_REDONDEO.keys())
        modo = c1.selectbox("Cómputo del tiempo trabajado", modos, index=modos.index(r["redondeo"]),
                            format_func=lambda k: motor.ETQ_REDONDEO[k],
                            help="Bloques de media hora: 07:35 → 07:30 y 08:58 → 09:00.")
        dirs = ["cercano", "abajo"]
        direccion = c2.selectbox("Redondear", dirs, index=dirs.index(r["redondeo_dir"]),
                                 format_func=lambda k: "Al más cercano" if k == "cercano" else "Siempre hacia abajo",
                                 disabled=(modo == "exacto"))

        pen = st.toggle("Penalizar tardanza en esta área", value=bool(r["penalizacion"]))
        c1, c2 = st.columns(2)
        tol = c1.number_input("Tolerancia (minutos tarde permitidos)", 0, 120, int(r["tolerancia_min"]),
                              disabled=not pen, help="0 = cualquier minuto tarde se penaliza.")
        desc = c2.number_input("Descuento (minutos)", 0, 480, int(r["descuento_min"]), step=15,
                               disabled=not pen, help="60 = una hora.")
        st.divider()
        st.subheader("⏱️ Tolerancia de entrada y salida (solo esta área)")
        c3, c4 = st.columns(2)
        tol_ent = c3.number_input("Tolerancia entrada (min antes del turno)", 0, 120, int(r.get("tol_entrada_min", 0)), step=5,
                                  help="Si entra hasta X min antes del inicio del turno, se trata como si entró a la hora oficial (no cuenta temprano).")
        tol_sal = c4.number_input("Tolerancia salida (min después del turno)", 0, 120, int(r.get("tol_salida_min", 0)), step=5,
                                  help="Si sale hasta X min después del fin del turno, se trata como si salió a la hora de fin (no cuenta como extra).")
        st.caption("La hora oficial se detecta sola: es la hora en punto de la ventana en que cae la entrada "
                   "(ej.: entrar 06:02 → 2 min tarde respecto a las 06:00). El descuento sale de las horas normales.")

        b1, b2 = st.columns([1, 1])
        if b1.button("💾 Guardar área", type="primary"):
            if None in (motor.hhmm_a_min(bd), motor.hhmm_a_min(bm), motor.hhmm_a_min(bn)):
                st.error("Las bases deben tener formato HH:MM (ej.: 07:20).")
            else:
                cfg["areas"][sel] = {
                    "base_diurna": bd.strip(), "base_mixta": bm.strip(), "base_nocturna": bn.strip(),
                    "redondeo": modo, "redondeo_dir": direccion, "penalizacion": bool(pen),
                    "tolerancia_min": int(tol), "descuento_min": int(desc),
                    "tol_entrada_min": int(tol_ent), "tol_salida_min": int(tol_sal)}
                guardar()
                database.registrar_movimiento(ss.usuario, "EDITAR_AREA", f"Editó reglas del área '{sel}'")
                ss.res = None
                ss.excel = None
                st.success("Área guardada.")
                st.rerun()
        if sel != motor.SIN_AREA and b2.button("🗑️ Eliminar esta área"):
            for g in cfg["personal"].values():
                if g.get("area") == sel:
                    g["area"] = motor.SIN_AREA
            del cfg["areas"][sel]
            guardar()
            database.registrar_movimiento(ss.usuario, "ELIMINAR_AREA", f"Eliminó el área '{sel}'")
            ss.res = None
            ss.excel = None
            st.rerun()


# ----------------------------------------------------------------------------
# PÁGINA 4: REGLAS GENERALES
# ----------------------------------------------------------------------------
def pagina_generales():
    if ss.rol != "admin":
        st.error("🚫 Acceso denegado: esta función es solo para administradores.")
        return
    hero("Reglas generales", "Horarios oficiales, márgenes de tolerancia y emparejado de marcaciones.")
    g = cfg["general"]
    with st.container(border=True):
        c1, c2 = st.columns(2)
        antes = c1.number_input("Margen ANTES de la hora oficial (min)", 0, 59, int(g["margen_antes"]))
        despues = c2.number_input("Margen DESPUÉS de la hora oficial (min)", 0, 59, int(g["margen_despues"]))
        st.markdown("**Horarios oficiales** (la jornada se define solo por la hora de entrada)")

        st.divider()
        st.subheader("⏱️ Tolerancia de entrada y salida")
        col_t1, col_t2 = st.columns(2)
        tol_entrada = col_t1.number_input(
            "Tolerancia entrada (min antes del turno)",
            0, 120, int(database.obtener_tolerancia()["entrada"]), step=5,
            help="Si el trabajador entra hasta X minutos ANTES del inicio del turno, se trata como si entró exactamente a la hora del turno (no cuenta temprano)."
        )
        tol_salida = col_t2.number_input(
            "Tolerancia salida (min después del turno)",
            0, 120, int(database.obtener_tolerancia()["salida"]), step=5,
            help="Si el trabajador sale hasta X minutos DESPUÉS del fin del turno, se trata como si salió exactamente a la hora de fin (no cuenta como extra)."
        )
        df = pd.DataFrame([{"Turno": t.get("detalle", t["nombre"]), "Jornada": t["nombre"],
                            "Primera hora oficial": t["inicio"], "Última hora oficial": t["fin"]}
                           for t in g["turnos"]])
        ed = st.data_editor(df, hide_index=True, num_rows="fixed", disabled=["Turno", "Jornada"])
        c1, c2 = st.columns(2)
        mh = c1.number_input("Máx. horas entre entrada y salida de un mismo turno", 6, 24, int(g["max_horas_turno"]),
                             help="Se usa para unir entrada y salida cuando el reporte las separa por día.")
        md = c2.number_input("Marcaciones repetidas (min)", 0, 30, int(g["minutos_duplicada"]),
                             help="Marcaciones más juntas que esto se consideran una sola.")
        st.caption("Hora de comida: NO se descuenta (tiempo corrido).")

        # Vista previa de ventanas
        prev = []
        for _, r in ed.iterrows():
            i, f = motor.hhmm_a_min(r["Primera hora oficial"]), motor.hhmm_a_min(r["Última hora oficial"])
            if i is not None and f is not None:
                prev.append({"Turno": r["Turno"],
                             "Entrada válida desde": motor.min_a_hhmm((i - antes) % 1440),
                             "hasta": motor.min_a_hhmm((f + despues) % 1440)})
        st.markdown("**Ventanas resultantes**")
        st.dataframe(pd.DataFrame(prev), hide_index=True)

        if st.button("💾 Guardar reglas generales", type="primary"):
            ok = all(motor.hhmm_a_min(x) is not None
                     for x in list(ed["Primera hora oficial"]) + list(ed["Última hora oficial"]))
            if not ok:
                st.error("Las horas deben tener formato HH:MM.")
            else:
                for k, (_, r) in enumerate(ed.iterrows()):
                    g["turnos"][k]["inicio"] = r["Primera hora oficial"].strip()
                    g["turnos"][k]["fin"] = r["Última hora oficial"].strip()
                g.update({"margen_antes": int(antes), "margen_despues": int(despues),
                          "max_horas_turno": int(mh), "minutos_duplicada": int(md)})
                database.guardar_tolerancia(tol_entrada, tol_salida)
                guardar()
                database.registrar_movimiento(ss.usuario, "EDITAR_REGLAS_GENERALES", "Editó reglas generales, márgenes y tolerancia de entrada/salida")
                ss.res = None
                ss.excel = None
                st.success("Reglas generales guardadas.")

    # ---- GESTIÓN DE FERIADOS LOCALES Y EXCEPCIONES
    with st.container(border=True):
        st.markdown("**📅 Feriados Locales y Excepciones por Sede**")
        st.caption("Los asuetos nacionales de Guatemala (Art. 127 y Semana Santa) se calculan automáticamente. "
                   "Aquí puedes agregar feriados locales específicos (ej. fiesta patronal de una sede o días puente).")

        cfg.setdefault("feriados_locales", [])
        
        # Formulario para agregar feriado local
        c1, c2, c3, c4 = st.columns([2, 3, 2, 1])
        f_fecha = c1.date_input("Fecha feriado")
        f_desc = c2.text_input("Descripción", placeholder="Ej.: Feria patronal")
        sedes_disp = sorted({p["sede"] for p in cfg["personal"].values() if p["sede"]})
        f_sede = c3.selectbox("Sede", ["Todas las sedes"] + sedes_disp)
        if c4.button("➕ Agregar"):
            desc_val = f_desc.strip()
            if desc_val:
                s_val = "" if f_sede == "Todas las sedes" else f_sede
                cfg["feriados_locales"].append({
                    "fecha": f_fecha.strftime("%Y-%m-%d"),
                    "descripcion": desc_val,
                    "sede": s_val
                })
                guardar()
                database.registrar_movimiento(ss.usuario, "AGREGAR_FERIADO", f"Agregó feriado local '{desc_val}' para {f_fecha.strftime('%Y-%m-%d')}")
                ss.res = None
                ss.excel = None
                st.success("Feriado local agregado.")
                st.rerun()
            else:
                st.warning("Escribe una descripción para el feriado.")

        # Tabla de feriados locales existentes
        if cfg["feriados_locales"]:
            df_feriados = pd.DataFrame([{
                "Fecha": fl["fecha"],
                "Descripción": fl["descripcion"],
                "Sede": fl["sede"] if fl["sede"] else "Todas",
            } for fl in cfg["feriados_locales"]])
            st.dataframe(df_feriados, hide_index=True)

            # Opción para eliminar
            idx_eliminar = st.selectbox(
                "Seleccionar feriado a eliminar",
                options=range(len(cfg["feriados_locales"])),
                format_func=lambda i: f"{cfg['feriados_locales'][i]['fecha']} - {cfg['feriados_locales'][i]['descripcion']} ({cfg['feriados_locales'][i]['sede'] or 'Todas'})"
            )
            if st.button("🗑️ Eliminar feriado seleccionado", type="secondary"):
                cfg["feriados_locales"].pop(idx_eliminar)
                guardar()
                database.registrar_movimiento(ss.usuario, "ELIMINAR_FERIADO", "Eliminó un feriado local")
                ss.res = None
                ss.excel = None
                st.success("Feriado eliminado.")
                st.rerun()
        else:
            st.info("No hay feriados locales configurados.")


# ----------------------------------------------------------------------------
# PÁGINA 5: GESTIÓN DE USUARIOS (solo admin)
# ----------------------------------------------------------------------------
def pagina_usuarios():
    if ss.rol != "admin":
        st.error("🚫 Acceso denegado: esta función es solo para administradores.")
        return

    hero("Gestión de usuarios", "Crea, edita y elimina usuarios del sistema de asistencia.")

    usuarios = database.obtener_usuarios()

    # Tabla de usuarios existentes
    st.markdown("### Usuarios registrados")
    if usuarios:
        df_usuarios = pd.DataFrame([
            {"Usuario": u["usuario"], "Rol": u["rol"]}
            for u in usuarios
        ])
        st.dataframe(df_usuarios, hide_index=True, use_container_width=True)
    else:
        st.info("No hay usuarios registrados.")

    st.divider()

    # Crear nuevo usuario
    st.markdown("### Crear usuario nuevo")
    c1, c2, c3 = st.columns([2, 2, 1])
    nuevo_usuario = c1.text_input("Nombre de usuario", key="nuevo_usuario")
    nueva_password = c2.text_input("Contraseña", type="password", key="nueva_password")
    nuevo_rol = c3.selectbox("Rol", ["invitado", "admin"], key="nuevo_rol")
    if st.button("➕ Crear usuario", use_container_width=True, key="btn_crear_usuario"):
        if not nuevo_usuario or not nueva_password:
            st.warning("Usuario y contraseña son obligatorios.")
        else:
            try:
                database.crear_usuario(nuevo_usuario, nueva_password, nuevo_rol)
                database.registrar_movimiento(ss.usuario, "CREAR_USUARIO", f"Creó usuario '{nuevo_usuario}' con rol '{nuevo_rol}'")
                st.success(f"Usuario '{nuevo_usuario}' creado con rol '{nuevo_rol}'.")
                st.rerun()
            except Exception as e:
                st.error(f"No se pudo crear el usuario: {e}")

    st.divider()

    # Cambiar rol de usuario existente
    st.markdown("### Cambiar rol de usuario")
    if usuarios:
        usuario_para_editar = st.selectbox(
            "Seleccionar usuario",
            options=[u["usuario"] for u in usuarios],
            key="usuario_editar"
        )
        usuario_actual = next(u for u in usuarios if u["usuario"] == usuario_para_editar)
        rol_actual = usuario_actual["rol"]
        nuevo_rol_select = st.selectbox(
            "Nuevo rol",
            ["invitado", "admin"],
            index=0 if rol_actual == "invitado" else 1,
            key="nuevo_rol_select"
        )
        if st.button("💾 Cambiar rol", use_container_width=True, key="btn_cambiar_rol"):
            if usuario_para_editar == ss.usuario:
                st.warning("No puedes cambiar tu propio rol desde aquí.")
            else:
                database.cambiar_rol(usuario_para_editar, nuevo_rol_select)
                database.registrar_movimiento(ss.usuario, "CAMBIAR_ROL", f"Cambió rol de '{usuario_para_editar}' a '{nuevo_rol_select}'")
                st.success(f"Rol de '{usuario_para_editar}' cambiado a '{nuevo_rol_select}'.")
                st.rerun()

    st.divider()

    # Resetear contraseña de usuario existente
    st.markdown("### Resetear contraseña")
    if usuarios:
        usuario_para_password = st.selectbox(
            "Seleccionar usuario para cambiar su contraseña",
            options=[u["usuario"] for u in usuarios],
            key="usuario_password"
        )
        nueva_password_reset = st.text_input("Nueva contraseña", type="password", key="nueva_password_reset")
        if st.button("🔑 Resetear contraseña", use_container_width=True, key="btn_resetear_password"):
            if not nueva_password_reset:
                st.warning("La contraseña no puede estar vacía.")
            else:
                try:
                    database.resetear_password(usuario_para_password, nueva_password_reset)
                    database.registrar_movimiento(ss.usuario, "RESETEAR_PASSWORD", f"Resetear contraseña de '{usuario_para_password}'")
                    st.success(f"Contraseña de '{usuario_para_password}' actualizada.")
                    st.rerun()
                except Exception as e:
                    st.error(f"No se pudo actualizar la contraseña: {e}")

    st.divider()

    # Cambiar nombre de usuario
    st.markdown("### Cambiar nombre de usuario")
    if usuarios:
        usuarios_renombrables = [u for u in usuarios if u["usuario"] != ss.usuario]
        if usuarios_renombrables:
            usuario_para_renombrar = st.selectbox(
                "Seleccionar usuario",
                options=[u["usuario"] for u in usuarios_renombrables],
                key="usuario_renombrar"
            )
            nuevo_nombre = st.text_input("Nuevo nombre de usuario", key="nuevo_nombre_usuario")
            if st.button("📝 Cambiar nombre", use_container_width=True, key="btn_cambiar_nombre"):
                if not nuevo_nombre.strip():
                    st.warning("El nombre de usuario no puede estar vacío.")
                elif nuevo_nombre.strip() in [u["usuario"] for u in usuarios]:
                    st.warning("Ese nombre de usuario ya existe.")
                else:
                    try:
                        database.cambiar_nombre_usuario(usuario_para_renombrar, nuevo_nombre.strip())
                        database.registrar_movimiento(ss.usuario, "RENOMBRAR_USUARIO", f"Renombró '{usuario_para_renombrar}' a '{nuevo_nombre.strip()}'")
                        st.success(f"Usuario '{usuario_para_renombrar}' renombrado a '{nuevo_nombre.strip()}'.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"No se pudo cambiar el nombre: {e}")
        else:
            st.info("No hay usuarios que se puedan renombrar (no puedes renombrarte a ti mismo).")

    st.divider()

    # Eliminar usuario
    st.markdown("### Eliminar usuario")
    if usuarios:
        # No permitir eliminar al usuario con sesión activa
        usuarios_eliminables = [u for u in usuarios if u["usuario"] != ss.usuario]
        # No permitir eliminar al último admin
        admins = [u for u in usuarios if u["rol"] == "admin"]
        if len(admins) == 1:
            usuarios_eliminables = [u for u in usuarios_eliminables if u["rol"] != "admin"]

        if usuarios_eliminables:
            usuario_para_eliminar = st.selectbox(
                "Seleccionar usuario a eliminar",
                options=[u["usuario"] for u in usuarios_eliminables],
                key="usuario_eliminar"
            )
            if st.button("🗑️ Eliminar usuario", type="secondary", use_container_width=True, key="btn_eliminar usuario"):
                database.eliminar_usuario(usuario_para_eliminar)
                database.registrar_movimiento(ss.usuario, "ELIMINAR_USUARIO", f"Eliminó usuario '{usuario_para_eliminar}'")
                st.success(f"Usuario '{usuario_para_eliminar}' eliminado.")
                st.rerun()
        else:
            st.info("No hay usuarios que se puedan eliminar (no puedes eliminarte a ti mismo, y debe quedar al menos un administrador).")


# ----------------------------------------------------------------------------
# PÁGINA: RESUMEN GRÁFICO
# ----------------------------------------------------------------------------
def pagina_resumen_grafico():
    if not ss.res:
        st.info("Procesa primero un reporte en «📥 Procesar reporte» para ver los gráficos.")
        return
    res = ss.res
    cfg = ss.cfg
    hero("📊 Resumen Gráfico",
         "Visualización de horas extras, ausencias y distribución por área.")

    turnos = res["turnos"]
    detalle = res.get("detalle_diario", [])
    personas = res["personas"]

    # --- Métricas globales ---
    c1, c2, c3, c4 = st.columns(4)
    total_personas = len(personas)
    total_turnos = len(turnos)
    total_normales = sum(t["normales"] for t in turnos)
    total_extras = sum(t["extras"] for t in turnos)
    total_extras_esp = sum(t.get("extras_especiales", 0) for t in turnos)
    total_desc = sum(t["descuento"] for t in turnos)
    total_incidencias = len(res["incidencias"])

    c1.metric("👥 Trabajadores", total_personas)
    c2.metric("⏱ Turnos completos", total_turnos)
    c3.metric("🕒 Horas normales", motor.min_a_hhmm(total_normales))
    c4.metric("⚡ Horas extras", motor.min_a_hhmm(total_extras + total_extras_esp))

    c5, c6 = st.columns(2)
    c5.metric("💸 Descuentos tardanza", motor.min_a_hhmm(total_desc))
    c6.metric("⚠ Incidencias", total_incidencias)

    st.divider()

    # --- Gráfico: Horas extras por área ---
    st.markdown("### ⚡ Horas extras por área")
    areas_extra = {}
    for t in turnos:
        a = t["area"]
        areas_extra[a] = areas_extra.get(a, 0) + t["extras"] + t.get("extras_especiales", 0)
    if areas_extra:
        df_area_extra = pd.DataFrame([
            {"Área": a, "Horas extras (min)": m}
            for a, m in sorted(areas_extra.items(), key=lambda x: -x[1])
        ])
        df_area_extra["Horas extras (HH:MM)"] = df_area_extra["Horas extras (min)"].apply(
            lambda m: motor.min_a_hhmm(m))
        st.bar_chart(df_area_extra.set_index("Área")["Horas extras (min)"])
        st.dataframe(df_area_extra[["Área", "Horas extras (HH:MM)"]], hide_index=True, use_container_width=True)
    else:
        st.info("No hay horas extras registradas.")

    st.divider()

    # --- Gráfico: Turnos por día (detalle diario) ---
    st.markdown("### 📅 Trabajadores activos por día")
    dias_con_trabajo = {}
    for t in detalle:
        if t.get("entrada") is not None:
            clave = t["entrada"].strftime("%d/%m/%Y") if hasattr(t["entrada"], "strftime") else str(t["entrada"])[:10]
            dias_con_trabajo[clave] = dias_con_trabajo.get(clave, 0) + 1
    if dias_con_trabajo:
        df_dias = pd.DataFrame([
            {"Fecha": d, "Trabajadores": n}
            for d, n in sorted(dias_con_trabajo.items())
        ])
        st.bar_chart(df_dias.set_index("Fecha")["Trabajadores"])
        st.dataframe(df_dias, hide_index=True, use_container_width=True)
    else:
        st.info("No hay datos de detalle diario.")

    st.divider()

    # --- Gráfico: Distribución de personas por área ---
    st.markdown("### 👥 Distribución de personal por área")
    areas_pers = {}
    for p in personas.values():
        a = p["area"]
        areas_pers[a] = areas_pers.get(a, 0) + 1
    if areas_pers:
        df_areas_pers = pd.DataFrame([
            {"Área": a, "Personas": n}
            for a, n in sorted(areas_pers.items(), key=lambda x: -x[1])
        ])
        st.bar_chart(df_areas_pers.set_index("Área")["Personas"])
        st.dataframe(df_areas_pers, hide_index=True, use_container_width=True)
    else:
        st.info("No hay personal asignado.")


# ----------------------------------------------------------------------------
# PÁGINA: HISTORIAL DE REPORTES
# ----------------------------------------------------------------------------
def pagina_historial():
    if ss.rol != "admin":
        st.error("🚫 Acceso denegado: esta función es solo para administradores.")
        return
    hero("📜 Historial de Reportes Procesados",
         "Listado de todos los reportes procesados y guardados en el sistema.")

    historial = database.obtener_historial_reportes(limite=100)
    if not historial:
        st.info("No hay reportes procesados aún.")
        return

    df_hist = pd.DataFrame([{
        "ID": r["id"],
        "Archivo": r["nombre_archivo"],
        "Fecha y hora": r["fecha_proceso"],
        "Período": r["periodo"],
        "Personas": r["total_personas"],
        "Turnos": r["total_turnos"],
        "Horas normales": motor.min_a_hhmm(r["total_horas_normales"]),
        "Horas extras": motor.min_a_hhmm(r["total_horas_extras"]),
        "Descuentos": motor.min_a_hhmm(r["total_descuentos"]),
        "Incidencias": r["total_incidencias"],
    } for r in historial])

    st.dataframe(df_hist, hide_index=True, use_container_width=True)

    st.divider()
    st.markdown("### 🗑️ Eliminar registro del historial")
    ids = [r["id"] for r in historial]
    if ids:
        id_eliminar = st.selectbox(
            "Seleccionar reporte a eliminar",
            options=ids,
            format_func=lambda i: f"{i} - {next(r['nombre_archivo'] for r in historial if r['id'] == i)}",
        )
        if st.button("🗑️ Eliminar seleccionado", type="secondary"):
            database.eliminar_reporte_historial(id_eliminar)
            st.success("Registro eliminado del historial.")
            st.rerun()


# ----------------------------------------------------------------------------
# PÁGINA: HISTORIAL DE MOVIMIENTOS (AUDITORÍA)
# ----------------------------------------------------------------------------
def pagina_auditoria():
    if ss.rol != "admin":
        st.error("🚫 Acceso denegado: esta función es solo para administradores.")
        return
    hero("📜 Historial de Movimientos",
         "Registro de todas las acciones realizadas por los usuarios en el sistema.")

    audit_log = database.obtener_audit_log(limite=200)
    if not audit_log:
        st.info("No hay movimientos registrados aún.")
        return

    df_audit = pd.DataFrame([{
        "ID": r["id"],
        "Usuario": r["usuario"],
        "Acción": r["accion"],
        "Detalle": r["detalle"] or "",
        "Fecha y hora": r["fecha"],
        "IP": r["ip"] or "",
    } for r in audit_log])

    st.dataframe(df_audit, hide_index=True, use_container_width=True)

    st.divider()
    st.markdown("### 🔍 Filtrar por usuario")
    usuarios_audit = sorted(set(r["usuario"] for r in audit_log))
    usuario_filtro = st.selectbox("Seleccionar usuario", ["Todos"] + usuarios_audit)
    if usuario_filtro != "Todos":
        df_filtrado = df_audit[df_audit["Usuario"] == usuario_filtro]
        st.dataframe(df_filtrado, hide_index=True, use_container_width=True)


# ----------------------------------------------------------------------------
{"📥 Procesar reporte": pagina_procesar, "👥 Personal y áreas": pagina_personal,
 "🧩 Reglas por área": pagina_reglas_area, "⚙️ Reglas generales": pagina_generales,
 "👤 Usuarios": pagina_usuarios,
 "📊 Resumen gráfico": pagina_resumen_grafico,
 "📜 Historial de reportes": pagina_historial,
 "📜 Historial de movimientos": pagina_auditoria}[pagina]()
