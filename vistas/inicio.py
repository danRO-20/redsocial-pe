import pandas as pd
import streamlit as st

from redsocial import servicios
from vistas import estado
from vistas.graficos import COLOR_REGION, PALETA, figura_red

estado.encabezado("RS", "Panel general", "Planificador de campañas de salud pública",
    "El equipo de comunicación digital de una entidad de salud debe difundir campañas de prevención y desmentir rumores "
    "en Lima, Arequipa y Trujillo con un presupuesto limitado. La red social se modela como un <b>grafo de dos capas</b> "
    "(amistades y flujos de información) y cada módulo responde una decisión con algoritmos del curso.",
    ["Grafo de 2 capas", "2 100 usuarios", "6 módulos de decisión", "Editor en vivo"])
estado.etiqueta_version()

red = estado.red()
r = estado.calcular(("resumen",), servicios.resumen)
if not estado.mostrar_resultado(r):
    st.stop()
d = r.datos
c = st.columns(6)
c[0].metric("Usuarios", estado.num(d["usuarios"]))
c[1].metric("Amistades", estado.num(d["amistades"]))
c[2].metric("Arcos de flujo", estado.num(d["arcos"]))
c[3].metric("Componentes", d["componentes"])
c[4].metric("Bloque mayor", f"{d['pct_gigante']:.1f} %")
c[5].metric("Densidad", f"{d['densidad']:.4f}")

col1, col2 = st.columns([3, 1])
with col2:
    color_por = st.radio("Colorear por", ["Región", "Comunidad de referencia"], key="inicio_color")
    mostrar = st.slider("Amistades dibujadas (%)", 5, 100, 35, step=5, key="inicio_aristas",
                        help="Dibujar todas las amistades es más lento; la red se calcula completa igual.")
    st.markdown("**Cuentas**")
    st.dataframe(pd.DataFrame(d["tipos"].items(), columns=["tipo", "usuarios"]), hide_index=True,
                 width="stretch")
    st.markdown("**Regiones**")
    st.dataframe(pd.DataFrame(d["regiones"].items(), columns=["región", "usuarios"]), hide_index=True,
                 width="stretch")
with col1:
    if color_por == "Región":
        colores = None
        leyenda = list(COLOR_REGION.items())
    else:
        coms = sorted({red.comunidad(u) for u in red.usuarios})
        mapa = {c: PALETA[i % len(PALETA)] for i, c in enumerate(coms)}
        colores = {u: mapa[red.comunidad(u)] for u in red.usuarios}
        leyenda = None
    aristas = [(a, b) for i, (a, b, _) in enumerate(red.aristas_amistad()) if (i * 37) % 100 < mostrar]
    tam = {u: 4 + min(14, len(red.salida[u]) / 25) for u in red.usuarios}
    st.plotly_chart(figura_red(red, aristas=aristas, colores=colores, tamanos=tam, leyenda=leyenda, altura=620),
                    width="stretch")
    st.caption("Grafo completo de la capa de amistad. El tamaño del nodo es proporcional a cuántos usuarios "
               "reciben su contenido. Use la rueda del mouse para acercar y pase el cursor sobre un usuario.")

st.subheader("¿Qué decisión apoya cada módulo?")
st.dataframe(pd.DataFrame([
    ("M1 Segmentos", "Conocer los grupos de la audiencia", "Divide y vencerás + backtracking", "Adaptar el mensaje a cada segmento"),
    ("M2 Cámaras de eco", "Saber qué grupos están aislados", "SCC (Kosaraju) + orden topológico", "Priorizar los grupos que no recibirían el mensaje"),
    ("M3 Campaña", "Elegir con quién publicar con un presupuesto", "Voraz CELF con presupuesto (+ PD y fuerza bruta)", "Qué creadores o páginas contratar"),
    ("M4 Alcance", "Anticipar alcance y velocidad", "BFS + Bellman-Ford (k saltos) + Floyd-Warshall", "Cuándo y desde dónde reforzar"),
    ("M5 Puentes", "Saber dónde se corta la información", "Flujo máximo (Edmonds-Karp) + MST (Kruskal/Prim)", "Qué vínculos puente activar"),
    ("M6 Rumores", "Contener un rumor falso", "Orden topológico + PD en la cascada", "Dónde publicar primero el desmentido"),
], columns=["Módulo", "Necesidad del usuario", "Técnica", "Decisión que habilita"]), hide_index=True,
    width="stretch")
