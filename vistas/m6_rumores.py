import pandas as pd
import streamlit as st

from redsocial import servicios
from vistas import estado
from vistas.graficos import figura_arbol_cascada

estado.encabezado("M6", "Módulo M6 · Respuesta a desinformación", "Contener un rumor",
    "<b>Decisión:</b> dónde publicar primero el desmentido. Cada usuario se contagia una sola vez, así que la cascada "
    "es un árbol: el orden topológico y una programación dinámica cuentan cuántos reenvíos dependen de cada usuario.",
    ["Orden topológico", "Programación dinámica", "Simulación de rumores"])
estado.etiqueta_version()
red = estado.red()

panel = estado.panel()
modo = panel.radio("Rumor a analizar", ["Cascada registrada en el dataset", "Simular un rumor en la red actual"],
                horizontal=True)
c1, c2 = panel.columns([2, 1])
if modo.startswith("Cascada"):
    falsas = sorted(i for i, c in red.cascadas.items() if c["veracidad"] == "falsa")
    otras = sorted(i for i in red.cascadas if i not in falsas)
    if not red.cascadas:
        st.error("El dataset no tiene cascadas.")
        st.stop()
    ids = falsas + otras
    def etiqueta(i):
        c = red.cascadas[i]
        return f"#{i} · {c['veracidad']} · {c['tema']} · {len(c['aristas'])} aristas · semilla {c['semilla']}"
    id_c = c1.selectbox("Cascada", ids, format_func=etiqueta,
                        index=ids.index(max(falsas, key=lambda i: len(red.cascadas[i]["aristas"]))) if falsas else 0)
    semilla = None
else:
    ops = estado.opciones_usuarios()
    semilla = c1.selectbox("Cuenta que publica el rumor", ops, ops.index("U0524") if "U0524" in ops else 0,
                           format_func=estado.describir)
    id_c = None
n = c2.slider("Usuarios donde desmentir", 1, 15, 5)
r = estado.calcular(("rumor", id_c, semilla, n), servicios.rumor, id_c, semilla, n)
if not estado.mostrar_resultado(r):
    st.stop()
d = r.datos
st.markdown(f"**{d['titulo']}**")
if d.get("vacia"):
    st.stop()
a = d["analisis"]
m = st.columns(4)
m[0].metric("Usuarios alcanzados", d["total"])
m[1].metric("Niveles de reenvío", a["profundidad"])
m[2].metric("Reenvíos que se cortarían", d["cubiertos"], f"{100 * d['cubiertos'] / max(1, d['total']):.1f} %",
            delta_color="off")
m[3].metric("Ramas (raíces)", len(a["raices"]))
col1, col2 = st.columns([3, 2])
with col1:
    st.plotly_chart(figura_arbol_cascada(a, resaltados=[p["usuario"] for p in d["puntos"]]), width="stretch")
with col2:
    st.markdown("**Dónde publicar primero el desmentido**")
    st.dataframe(pd.DataFrame(d["puntos"]), hide_index=True, width="stretch")
    st.caption("descendientes = usuarios que recibieron el rumor a través de ese usuario (calculado con PD).")
