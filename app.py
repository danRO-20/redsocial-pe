"""RedSocial-PE · Sistema de apoyo a campañas de salud pública.
Trabajo Final 1ACC0184 Complejidad Algorítmica (UPC, 2026-20) · Caso 7: Redes sociales y comunidades.

Ejecución:  streamlit run app.py
"""
import os
import sys

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from vistas import estado  # noqa: E402

st.set_page_config(page_title="RedSocial-PE · Salud pública", page_icon=":material/health_and_safety:", layout="wide")
estado.aplicar_estilo()

paginas = {
    "Panel general": [
        st.Page("vistas/inicio.py", title="Resumen de la red", icon=":material/dashboard:", default=True),
        st.Page("vistas/editor.py", title="Editor de la red", icon=":material/edit_note:"),
    ],
    "Módulos de decisión": [
        st.Page("vistas/m1_segmentos.py", title="M1 · Segmentos de audiencia", icon=":material/groups:"),
        st.Page("vistas/m2_camaras.py", title="M2 · Cámaras de eco", icon=":material/sync_problem:"),
        st.Page("vistas/m3_campania.py", title="M3 · Campaña con presupuesto", icon=":material/campaign:"),
        st.Page("vistas/m4_alcance.py", title="M4 · Alcance y cadenas", icon=":material/share_reviews:"),
        st.Page("vistas/m5_puentes.py", title="M5 · Puentes entre grupos", icon=":material/hub:"),
        st.Page("vistas/m6_rumores.py", title="M6 · Contener un rumor", icon=":material/gpp_maybe:"),
    ],
    "Calidad": [
        st.Page("vistas/validacion.py", title="Pruebas y escalabilidad", icon=":material/verified:"),
    ],
}

red = estado.red()
estado.marca_lateral()

pagina = st.navigation(paginas)

with st.sidebar:
    st.markdown("**Estado de la red**")
    c1, c2 = st.columns(2)
    c1.metric("Usuarios", estado.num(red.n_usuarios))
    c2.metric("Amistades", estado.num(red.n_amistades))
    if red.historial:
        st.markdown(f'<div class="rs-estado editada">Red editada: <b>{len(red.historial)} cambio(s)</b>. '
                    "Todos los módulos se recalculan solos.</div>", unsafe_allow_html=True)
    else:
        st.markdown('<div class="rs-estado">Dataset original · Lima, Arequipa y Trujillo</div>', unsafe_allow_html=True)
    st.markdown('<div class="rs-pie">Datos sintéticos y seudonimizados (Ley N.° 29733).<br>'
                "1ACC0184 Complejidad Algorítmica · UPC 2026-20</div>", unsafe_allow_html=True)

pagina.run()
