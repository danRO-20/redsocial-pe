import pandas as pd
import streamlit as st

from redsocial import servicios
from vistas import estado
from vistas.graficos import GRIS, PALETA, figura_red

estado.encabezado("M1", "Módulo M1 · Conocer a la audiencia", "Segmentos de audiencia",
    "<b>Decisión:</b> adaptar el mensaje de la campaña a cada grupo. Divide y vencerás parte la red mientras la "
    "división aumente la modularidad; en cada segmento, el backtracking (Bron-Kerbosch) halla su núcleo de usuarios "
    "que son todos amigos entre sí.",
    ["Divide y vencerás", "Backtracking", "UFDS (contraste)", "Modularidad y NMI"])
estado.etiqueta_version()
red = estado.red()

panel = estado.panel()
c1, c2, c3 = panel.columns(3)
min_tam = c1.slider("Tamaño mínimo de un segmento", 5, 200, 20, help="Grupos menores no se vuelven a dividir.")
umbral = c2.slider("Umbral de UFDS para comparar (interacciones)", 1, 30, 12)
nucleos = c3.toggle("Calcular núcleos (backtracking)", True)

with st.spinner("Segmentando la audiencia…"):
    r = estado.calcular(("segmentar", min_tam, umbral, nucleos), servicios.segmentar, min_tam, umbral, nucleos)
if not estado.mostrar_resultado(r):
    st.stop()
d = r.datos
k = st.columns(5)
k[0].metric("Segmentos", len(d["segmentos"]))
k[1].metric("Modularidad Q", f"{d['modularidad']:.3f}",
            None if d["modularidad_real"] is None else f"real {d['modularidad_real']:.3f}", delta_color="off")
k[2].metric("Acierto (NMI)", "—" if d["nmi"] is None else f"{100 * d['nmi']:.1f} %")
k[3].metric("UFDS (NMI)", "—" if d["nmi_ufds"] is None else f"{100 * d['nmi_ufds']:.1f} %",
            f"{d['t_ufds']:.3f} s", delta_color="off")
k[4].metric("Divide y vencerás", f"{d['t_dyv']:.3f} s")

filas = d["segmentos"]
color_seg = {u: PALETA[i % len(PALETA)] for i, f in enumerate(filas) for u in f["miembros"]}
col1, col2 = st.columns([3, 2])
with col1:
    elegido = st.selectbox("Resaltar segmento", ["Todos"] + [f["segmento"] for f in filas])
    if elegido == "Todos":
        colores = {u: color_seg.get(u, GRIS) for u in red.usuarios}
        nodos, resalt = None, None
        aristas = [(a, b) for i, (a, b, _) in enumerate(red.aristas_amistad()) if i % 4 == 0]
    else:
        f = next(x for x in filas if x["segmento"] == elegido)
        nodos = f["miembros"]
        nucleo = set(f.get("miembros_nucleo", []))
        colores = {u: ("#d6336c" if u in nucleo else color_seg[u]) for u in nodos}
        aristas = None
        resalt = [(a, b) for a in nucleo for b in nucleo if a < b]
    st.plotly_chart(figura_red(red, nodos=nodos, colores=colores, aristas=aristas, resaltadas=resalt, altura=520),
                    width="stretch")
    if elegido != "Todos":
        st.caption(f"En rosado, el núcleo de {len(nucleo)} usuarios que son todos amigos entre sí: los mejores "
                   "voceros del segmento.")
with col2:
    tabla = pd.DataFrame([{k: v for k, v in f.items() if not k.startswith("miembros")} for f in filas])
    st.dataframe(tabla, hide_index=True, width="stretch", height=520,
                 column_config={"pct_region": st.column_config.NumberColumn("% región", format="%d %%"),
                                "pct_tema": st.column_config.NumberColumn("% tema", format="%d %%"),
                                "coincidencia": st.column_config.NumberColumn("% comunidad real", format="%d %%"),
                                "nucleo": "núcleo", "nucleo_exacto": "núcleo exacto"})
