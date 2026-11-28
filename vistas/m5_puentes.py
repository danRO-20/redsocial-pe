import pandas as pd
import streamlit as st

from redsocial import servicios
from redsocial.red import REGIONES
from vistas import estado
from vistas.graficos import COLOR_REGION, figura_red

estado.encabezado("M5", "Módulo M5 · Vínculos entre grupos", "Puentes entre grupos",
    "<b>Decisión:</b> qué vínculos activar para que el mensaje cruce a otra comunidad o región. El flujo máximo "
    "mide cuántas publicaciones al mes pueden pasar; el corte mínimo señala el cuello de botella y el árbol de "
    "expansión máximo dibuja el esqueleto de las amistades más fuertes.",
    ["Edmonds-Karp", "Corte mínimo", "Kruskal y Prim"])
estado.etiqueta_version()
red = estado.red()

panel = estado.panel()
tipo = panel.radio("Comparar", ["comunidad", "region", "usuarios"], horizontal=True,
                format_func={"comunidad": "Comunidades", "region": "Regiones", "usuarios": "Usuarios elegidos"}.get)
c1, c2 = panel.columns(2)
if tipo == "comunidad":
    coms = sorted({red.comunidad(u) for u in red.usuarios} - {"SIN_COMUNIDAD", "NUEVO"})
    if len(coms) < 2:
        st.error("Se necesitan al menos dos comunidades.")
        st.stop()
    o = c1.selectbox("Origen", coms, index=coms.index("C08") if "C08" in coms else 0)
    dd = c2.selectbox("Destino", coms, index=coms.index("C17") if "C17" in coms else 1)
elif tipo == "region":
    o = c1.selectbox("Origen", REGIONES, 0)
    dd = c2.selectbox("Destino", REGIONES, 2)
else:
    ops = estado.opciones_usuarios()
    o = tuple(c1.multiselect("Usuarios de origen", ops, ops[:1], format_func=estado.describir, placeholder="Elija usuarios…"))
    dd = tuple(c2.multiselect("Usuarios de destino", ops, ops[-1:], format_func=estado.describir, placeholder="Elija usuarios…"))
with st.spinner("Calculando el flujo máximo…"):
    r = estado.calcular(("puentes", tipo, o, dd), servicios.puentes, tipo, o, dd)
if not estado.mostrar_resultado(r):
    st.stop()
d = r.datos
m = st.columns(4)
m[0].metric("Flujo máximo", f"{d['flujo']} publ./mes")
m[1].metric("Arcos del corte mínimo", len(d["corte"]))
m[2].metric("Entre regiones", d["tipos_corte"].get("entre regiones", 0))
m[3].metric("Esqueleto: Kruskal = Prim", f"{d['peso_kruskal_mayor']} = {d['peso_prim']}",
            "coinciden" if d["peso_kruskal_mayor"] == d["peso_prim"] else "no coinciden", delta_color="off",
            help="Peso del árbol de expansión máximo de la componente mayor (interacciones).")

A, B = set(d["A"]), set(d["B"])
nodos = sorted(A | B)
colores = {u: "#2a78d6" if u in A else "#1baf7a" for u in nodos}
corte = [(c["origen"], c["destino"]) for c in d["corte"]]
extremos = {x for par in corte for x in par}
for u in extremos:
    colores[u] = "#d6336c"
    if u not in nodos:
        nodos.append(u)
arbol = [(a, b) for a, b, _ in d["arbol"]]
st.plotly_chart(figura_red(red, nodos=nodos, colores=colores, aristas=arbol, resaltadas=corte[:400], altura=520,
                           color_arista="#b9b8b0",
                           leyenda=[("Origen", "#2a78d6"), ("Destino", "#1baf7a"), ("Extremo del corte", "#d6336c")]),
                width="stretch")
st.caption("Gris: esqueleto de amistades más fuertes (MST máximo). Rosado: arcos del corte mínimo (cuello de botella).")
st.markdown("**Conexiones del corte mínimo** (reforzarlas aumenta el flujo de información)")
st.dataframe(pd.DataFrame(d["corte"]), hide_index=True, width="stretch", height=280)
