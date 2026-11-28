import pandas as pd
import streamlit as st

from redsocial import servicios
from redsocial.red import REGIONES
from vistas import estado
from vistas.graficos import GRIS, figura_barras, figura_red

estado.encabezado("M3", "Módulo M3 · Inversión en difusión", "Campaña con presupuesto",
    "<b>Decisión:</b> qué creadores o páginas contratar sin pasarse del presupuesto. Es un problema NP-difícil: el "
    "voraz CELF agrega la cuenta que aporta más personas <b>nuevas</b> (o más personas por sol) y solo recalcula la "
    "que va primera.",
    ["Voraz CELF", "Programación dinámica (mochila)", "Fuerza bruta (validación)", "Simulación Monte Carlo"])
estado.etiqueta_version()
red = estado.red()

with st.form("form_m3"):
    c1, c2, c3 = st.columns(3)
    presupuesto = c1.number_input("Presupuesto (S/)", 10, 100_000, 3000, step=100)
    k = c2.slider("Máximo de cuentas k", 1, 20, 5)
    R = c3.select_slider("Simulaciones R", [50, 100, 200, 500, 1000], 200)
    c4, c5, c6 = st.columns(3)
    regiones = c4.multiselect("Regiones de las cuentas (vacío = todas)", REGIONES, placeholder="Todas las regiones")
    tipos = c5.multiselect("Tipos de cuenta candidatas", ["creador", "pagina", "persona"], ["creador", "pagina"],
                           placeholder="Elija al menos un tipo")
    validar = c6.toggle("Validar contra fuerza bruta (12 mejores)", False,
                        help="Calcula el óptimo exacto en una instancia pequeña para medir la calidad del voraz.")
    st.form_submit_button("Calcular campaña", type="primary")

with st.spinner("Simulando la difusión y eligiendo cuentas…"):
    r = estado.calcular(("campania", presupuesto, k, tuple(regiones), tuple(tipos), R, validar), servicios.campania,
                        presupuesto, k, tuple(regiones), tuple(tipos), R, validar)
if not estado.mostrar_resultado(r):
    st.stop()
d = r.datos
sol = d["solucion"]
kp = st.columns(5)
kp[0].metric("Alcance esperado", f"≈ {sol['alcance']:.0f}", help="Personas que reciben el mensaje, promedio de las simulaciones.")
kp[1].metric("Costo total", f"S/ {sol['gasto']:,}".replace(",", " "))
kp[2].metric("Costo por persona", f"S/ {d.get('costo_por_usuario', 0):.2f}")
kp[3].metric("Evaluaciones de σ", sol["evaluaciones"], f"criterio: {sol['criterio']}", delta_color="off")
kp[4].metric("Candidatas", d["candidatas"])

col1, col2 = st.columns([3, 2])
with col1:
    prob = d["probabilidad"]
    semillas = set(sol["semillas"])
    alcanzados = [u for u, p in prob.items() if p >= 0.05 and u in red.usuarios]
    nodos = sorted(set(alcanzados) | semillas)
    colores = {u: "#d6336c" if u in semillas else "#2a78d6" for u in nodos}
    tam = {u: 16 if u in semillas else 3 + 12 * prob.get(u, 0) for u in nodos}
    textos = {u: f"Probabilidad de recibir el mensaje: {100 * prob.get(u, 0):.0f} %" for u in nodos}
    arcos = [(o, dd) for o in semillas for dd in red.salida.get(o, {}) if dd in set(nodos)]
    st.plotly_chart(figura_red(red, nodos=nodos, colores=colores, aristas=arcos, tamanos=tam, textos=textos,
                               altura=460, color_arista="#e3c4cf"), width="stretch")
    st.caption("En rosado, las cuentas elegidas; en azul, los usuarios que reciben el mensaje en al menos el 5 % de "
               "las simulaciones (tamaño según la probabilidad).")
with col2:
    comp = pd.DataFrame([
        ("Voraz CELF", sol["alcance"], sol["gasto"], len(sol["semillas"])),
        ("Por seguidores", d["grado"]["alcance"], d["grado"]["gasto"], len(d["grado"]["semillas"])),
        ("Mochila 0/1 (PD)", d["mochila"]["alcance"], d["mochila"]["gasto"], len(d["mochila"]["semillas"])),
    ], columns=["estrategia", "alcance", "gasto", "cuentas"])
    comp["S/ por persona"] = (comp.gasto / comp.alcance.where(comp.alcance > 0)).round(2)
    st.plotly_chart(figura_barras(comp.estrategia, comp.alcance.round(1), titulo_y="Personas alcanzadas",
                                  color=["#d6336c", GRIS, GRIS], texto=comp.alcance.round(0), altura=260),
                    width="stretch")
    st.dataframe(comp.round(1), hide_index=True, width="stretch")
    if "fuerza_bruta" in d:
        fb = d["fuerza_bruta"]
        st.success(f"Óptimo exacto (fuerza bruta, 12 candidatas): {fb['alcance']:.1f} personas con "
                   f"{fb['evaluaciones']} evaluaciones. Voraz: {d['voraz_pequeno']['alcance']:.1f} "
                   f"({100 * d.get('razon_optimo', 0):.1f} %).")
st.markdown("**Cuentas recomendadas**")
st.dataframe(pd.DataFrame(d["detalle"]), hide_index=True, width="stretch")
