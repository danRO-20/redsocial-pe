import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from redsocial import servicios
from vistas import estado
from vistas.graficos import GRIS, PALETA, figura_red

estado.encabezado("M2", "Módulo M2 · Grupos aislados", "Cámaras de eco",
    "<b>Decisión:</b> priorizar los grupos cerrados que no recibirían el mensaje por sí solos. Una cámara de eco es "
    "una componente fuertemente conexa de la red de lazos fuertes; el orden topológico muestra quién informa a quién.",
    ["SCC (Kosaraju)", "Orden topológico (Kahn)", "O(V+E)"])
estado.etiqueta_version()
red = estado.red()

panel = estado.panel()
c1, c2 = panel.columns(2)
umbral = c1.slider("Umbral de lazo fuerte τ (interacciones en 90 días)", 1, 15, 5)
min_tam = c2.slider("Tamaño mínimo de una cámara", 2, 50, 5)
r = estado.calcular(("camaras", umbral, min_tam), servicios.camaras_de_eco, umbral, min_tam)
if not estado.mostrar_resultado(r):
    st.stop()
d = r.datos
k = st.columns(4)
k[0].metric("Cámaras de eco", len(d["camaras"]))
k[1].metric("Usuarios en cámaras", d["cubiertos"], f"{100 * d['cubiertos'] / max(1, red.n_usuarios):.1f} %",
            delta_color="off")
k[2].metric("SCC totales", d["n_scc"])
k[3].metric("Arcos fuertes", d["arcos_fuertes"])
if not d["camaras"]:
    st.stop()

col1, col2 = st.columns([3, 2])
with col1:
    color = {u: PALETA[i % len(PALETA)] for i, f in enumerate(d["camaras"]) for u in f["miembros"]}
    fuertes = [(o, dd) for o, dd, _ in red.arcos(umbral) if o in color and dd in color]
    st.plotly_chart(figura_red(red, colores={u: color.get(u, GRIS) for u in red.usuarios}, aristas=fuertes[:15000],
                               altura=480), width="stretch")
    st.caption("Cada color es una cámara de eco; en gris, usuarios fuera de ellas. Líneas: lazos fuertes.")
with col2:
    st.markdown("**Flujo entre cámaras (orden topológico)**")
    filas = sorted(d["camaras"], key=lambda f: (f["nivel"], f["camara"]))
    pos = {}
    por_nivel = {}
    for f in filas:
        por_nivel.setdefault(f["nivel"], []).append(f["camara"])
    for n, cs in por_nivel.items():
        for i, cm in enumerate(cs):
            pos[cm] = (i - (len(cs) - 1) / 2, -n)
    fig = go.Figure()
    for fl in d["flujos"]:
        a, b = pos[fl["de"]], pos[fl["a"]]
        fig.add_annotation(x=b[0], y=b[1], ax=a[0], ay=a[1], xref="x", yref="y", axref="x", ayref="y",
                           showarrow=True, arrowhead=2, arrowwidth=max(1, min(5, fl["arcos"] / 10)),
                           arrowcolor="#9b9a93", opacity=0.7)
    rol_color = {"fuente": "#1baf7a", "intermedia": "#2a78d6", "sumidero": "#eb6834", "aislada": "#d6336c"}
    fig.add_trace(go.Scatter(x=[pos[f["camara"]][0] for f in filas], y=[pos[f["camara"]][1] for f in filas],
                             mode="markers+text", text=[f["camara"] for f in filas], textposition="middle right",
                             marker=dict(size=[8 + f["usuarios"] / 8 for f in filas],
                                         color=[rol_color[f["rol"]] for f in filas]),
                             hovertext=[f"{f['camara']}: {f['usuarios']} usuarios · {f['region']} · {f['tema']} · "
                                        f"{f['rol']}" for f in filas], hoverinfo="text", showlegend=False))
    for rol, c in rol_color.items():
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", marker=dict(color=c, size=9), name=rol))
    fig.update_layout(height=480, margin=dict(l=0, r=0, t=10, b=0), plot_bgcolor="white", paper_bgcolor="white",
                      xaxis=dict(visible=False), yaxis=dict(visible=False),
                      legend=dict(orientation="h", y=1.05, x=0))
    st.plotly_chart(fig, width="stretch")
st.dataframe(pd.DataFrame([{k: v for k, v in f.items() if k != "miembros"} for f in d["camaras"]]),
             hide_index=True, width="stretch")
