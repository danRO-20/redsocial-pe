import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from redsocial import validacion
from vistas import estado
from vistas.graficos import PALETA

estado.encabezado("QA", "Calidad", "Pruebas y escalabilidad",
    "Cada algoritmo propio se ejecuta sobre la <b>red actual</b> (incluidas sus ediciones) y se compara con NetworkX, "
    "usado solo como referencia independiente. Luego se mide cómo crece el tiempo con el tamaño de la red.",
    ["Corrección vs NetworkX", "Voraz vs óptimo", "Escalabilidad"])
estado.etiqueta_version()
red = estado.red()

st.subheader("1. Corrección frente a NetworkX")
with st.spinner("Verificando cada algoritmo…"):
    try:
        filas = estado.calcular(("verificar",), validacion.verificar_contra_networkx)
    except Exception as e:                              # la verificacion nunca debe tumbar la aplicacion
        st.error(f"No se pudo completar la verificación: {e}")
        st.stop()
df = pd.DataFrame(filas)
ok = int(df.coincide.sum())
(st.success if ok == len(df) else st.error)(f"{ok} de {len(df)} pruebas coinciden con NetworkX en la red actual.")
st.dataframe(df, hide_index=True, width="stretch",
             column_config={"coincide": st.column_config.CheckboxColumn("coincide")})

st.subheader("2. Calidad del voraz frente al óptimo exacto")
if st.button("Calcular razón voraz / óptimo (fuerza bruta)"):
    st.session_state.calidad = (red.version, validacion.calidad_voraz(red))
cal = st.session_state.get("calidad")
if cal and cal[0] == red.version and cal[1]:
    c = cal[1]
    m = st.columns(3)
    m[0].metric("Voraz / óptimo", f"{100 * c['razon']:.1f} %")
    m[1].metric("Evaluaciones", f"{c['eval_voraz']} vs {c['eval_fb']}")
    m[2].metric("Tiempo", f"{c['t_voraz']:.2f} s vs {c['t_fb']:.2f} s")

st.subheader("3. Escalabilidad")
st.caption("Subredes de tamaño creciente (en orden BFS). Puede tardar alrededor de un minuto.")
if st.button("Ejecutar experimento de escalabilidad"):
    with st.spinner("Midiendo tiempos…"):
        st.session_state.escala = (red.version, validacion.escalabilidad(red))
esc = st.session_state.get("escala")
if esc and esc[0] == red.version and esc[1]:
    df = pd.DataFrame(esc[1])
    tecnicas = [c for c in df.columns if c not in ("usuarios", "amistades", "arcos")]
    fig = go.Figure()
    for i, t in enumerate(tecnicas):
        fig.add_trace(go.Scatter(x=df.usuarios, y=df[t], mode="lines+markers", name=t,
                                 line=dict(color=PALETA[i % len(PALETA)])))
    fig.update_layout(height=380, xaxis_title="usuarios (V)", yaxis_title="segundos", yaxis_type="log",
                      plot_bgcolor="white", paper_bgcolor="white", margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(fig, width="stretch")
    st.dataframe(df.round(4), hide_index=True, width="stretch")
