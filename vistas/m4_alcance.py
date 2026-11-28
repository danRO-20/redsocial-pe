import pandas as pd
import streamlit as st

from redsocial import servicios
from vistas import estado
from vistas.graficos import figura_barras, figura_red

estado.encabezado("M4", "Módulo M4 · Velocidad y alcance", "Alcance y cadenas de influencia",
    "<b>Decisión:</b> cuándo y desde dónde reforzar el mensaje. BFS cuenta a quiénes podría llegar nivel por nivel; "
    "Bellman-Ford con costo −ln p halla la cadena de reenvíos <b>más probable</b>; Floyd-Warshall identifica al "
    "líder local de una comunidad.",
    ["BFS", "Bellman-Ford (k saltos)", "Floyd-Warshall"])
estado.etiqueta_version()
red = estado.red()

opciones = estado.opciones_usuarios()
defecto = [u for u in ["U0524"] if u in red.usuarios] or opciones[:1]
panel = estado.panel()
c1, c2, c3 = panel.columns([2, 1, 1])
origenes = c1.multiselect("Cuentas de origen", opciones, defecto, format_func=estado.describir, max_selections=20,
                          placeholder="Elija una o más cuentas…")
k = c2.slider("Saltos máximos k", 1, 8, 3)
umbral = c3.select_slider("Probabilidad mínima", [0.001, 0.005, 0.01, 0.02, 0.05, 0.1], 0.01,
                          format_func=lambda x: f"{100 * x:g} %")
r = estado.calcular(("alcance", tuple(origenes), k, umbral), servicios.alcance, origenes, k, umbral)
if not estado.mostrar_resultado(r):
    st.stop()
d = r.datos
m = st.columns(4)
m[0].metric("Alcanzables (BFS)", d["alcanzables"], help="Usuarios a los que llega al menos un camino desde el origen.")
m[1].metric("Alcance esperado", f"≈ {d['esperado']:.0f}")
m[2].metric(f"Con probabilidad ≥ {100 * umbral:g} %", len(d["cadenas"]))
m[3].metric("Niveles BFS", max(d["niveles"]) if d["niveles"] else 0)

col1, col2 = st.columns([3, 2])
with col1:
    destinos = {c["destino"]: c for c in d["cadenas"][:300]}
    nodos = sorted(set(destinos) | set(origenes))
    colores = {u: "#d6336c" if u in origenes else "#2a78d6" for u in nodos}
    tam = {u: 15 if u in origenes else 4 + 40 * destinos[u]["probabilidad"] for u in nodos}
    resalt = []
    for c in d["cadenas"][:40]:
        ruta = c["cadena"].split(" → ")
        resalt += list(zip(ruta, ruta[1:]))
    textos = {u: f"Probabilidad {100 * c['probabilidad']:.2f} %<br>{c['cadena']}" for u, c in destinos.items()}
    st.plotly_chart(figura_red(red, nodos=nodos, colores=colores, aristas=[], resaltadas=resalt, tamanos=tam,
                               textos=textos, altura=460, flechas=True, color_resaltada="#e3a0b8"), width="stretch")
    st.caption("Usuarios que reciben el mensaje con la probabilidad mínima elegida; flechas: las 40 cadenas más probables.")
with col2:
    niv = d["niveles"]
    st.plotly_chart(figura_barras([f"nivel {n}" for n in niv], list(niv.values()), titulo_y="usuarios",
                                  texto=list(niv.values()), altura=240), width="stretch")
    st.dataframe(pd.DataFrame(d["por_region"].items(), columns=["región", "alcanzables"]), hide_index=True,
                 width="stretch")
st.markdown("**Cadenas de influencia más probables**")
st.dataframe(pd.DataFrame(d["cadenas"][:200]), hide_index=True, width="stretch", height=300,
             column_config={"probabilidad": st.column_config.ProgressColumn("probabilidad", min_value=0, max_value=0.5,
                                                                            format="%.4f")})

st.divider()
st.subheader("Líder local de una comunidad (Floyd-Warshall)")
coms = sorted({red.comunidad(u) for u in red.usuarios} - {"SIN_COMUNIDAD", "NUEVO"})
if coms:
    com = st.selectbox("Comunidad", coms, index=coms.index("C20") if "C20" in coms else 0)
    rl = estado.calcular(("lider", com), servicios.lider_de_comunidad, com)
    if estado.mostrar_resultado(rl):
        st.dataframe(pd.DataFrame(rl.datos["top"], columns=["usuario", "probabilidad media de alcance"]).round(4),
                     hide_index=True)
