"""Dibujos interactivos del grafo con Plotly (WebGL)."""
from __future__ import annotations

import plotly.graph_objects as go

COLOR_REGION = {"Lima": "#2a78d6", "Arequipa": "#eb6834", "Trujillo": "#1baf7a"}
PALETA = ["#2a78d6", "#eb6834", "#1baf7a", "#9b59b6", "#e6b800", "#d6336c", "#17a2b8", "#7f8c8d", "#8e5a2b",
          "#5c7cfa", "#2f9e44", "#f76707", "#ae3ec9", "#0ca678", "#e03131", "#1971c2", "#66a80f", "#f08c00",
          "#c2255c", "#495057"]
GRIS = "#c9c8c1"
OSCURO = "#3b3b3b"


def _lineas(pos, pares):
    xs, ys = [], []
    for a, b in pares:
        if a in pos and b in pos:
            xs += [pos[a][0], pos[b][0], None]
            ys += [pos[a][1], pos[b][1], None]
    return xs, ys


def figura_red(red, nodos=None, colores=None, aristas=None, resaltadas=None, tamanos=None, textos=None,
               leyenda=None, altura=560, color_arista=GRIS, color_resaltada="#d6336c", flechas=False,
               etiquetas=False):
    """nodos: lista a dibujar (por defecto todos). colores: {nodo: color}. aristas: [(a, b)] de fondo.
    resaltadas: [(a, b)] dibujadas encima. leyenda: [(nombre, color)] para la leyenda."""
    pos = red.posiciones
    nodos = [u for u in (nodos if nodos is not None else red.usuarios) if u in pos]
    conj = set(nodos)
    tamanos = tamanos or {}
    nodos.sort(key=lambda u: tamanos.get(u, 5))             # los nodos grandes (resaltados) se dibujan encima
    if aristas is None:
        aristas = [(a, b) for a, b, _ in red.aristas_amistad() if a in conj and b in conj]
    fig = go.Figure()
    xs, ys = _lineas(pos, aristas)
    fig.add_trace(go.Scattergl(x=xs, y=ys, mode="lines", line=dict(width=0.4, color=color_arista),
                               hoverinfo="skip", showlegend=False))
    if resaltadas:
        xs, ys = _lineas(pos, resaltadas)
        fig.add_trace(go.Scattergl(x=xs, y=ys, mode="lines", line=dict(width=1.8, color=color_resaltada),
                                   hoverinfo="skip", showlegend=False))
    colores = colores or {u: COLOR_REGION.get(red.region(u), OSCURO) for u in nodos}
    hover = []
    for u in nodos:
        at = red.usuarios[u]
        extra = f"<br>{textos[u]}" if textos and u in textos else ""
        hover.append(f"<b>{u}</b> · {at['tipo_cuenta']}<br>{at['region']} · {at.get('tema_interes', '')}"
                     f"<br>Amigos: {len(red.amigos.get(u, {}))} · Llega a: {len(red.salida.get(u, {}))}{extra}")
    fig.add_trace(go.Scattergl(
        x=[pos[u][0] for u in nodos], y=[pos[u][1] for u in nodos],
        mode="markers+text" if etiquetas else "markers",
        text=nodos if etiquetas else None, textposition="top center", textfont=dict(size=9),
        marker=dict(size=[tamanos.get(u, 5) for u in nodos], color=[colores.get(u, GRIS) for u in nodos],
                    line=dict(width=0.4, color="white")),
        hovertext=hover, hoverinfo="text", showlegend=False))
    if flechas and resaltadas and len(resaltadas) <= 150:
        for a, b in resaltadas:
            if a in pos and b in pos:
                fig.add_annotation(x=pos[b][0], y=pos[b][1], ax=pos[a][0], ay=pos[a][1], xref="x", yref="y",
                                   axref="x", ayref="y", showarrow=True, arrowhead=2, arrowsize=1, arrowwidth=1,
                                   arrowcolor=color_resaltada, opacity=0.8)
    for nombre, color in leyenda or []:
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", marker=dict(size=9, color=color), name=nombre))
    fig.update_layout(height=altura, margin=dict(l=0, r=0, t=10, b=0), plot_bgcolor="white", paper_bgcolor="white",
                      xaxis=dict(visible=False), yaxis=dict(visible=False, scaleanchor="x"),
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0), dragmode="pan")
    return fig


def figura_barras(x, y, titulo_x="", titulo_y="", color="#2a78d6", altura=300, texto=None):
    fig = go.Figure(go.Bar(x=x, y=y, marker_color=color, text=texto, textposition="outside", cliponaxis=False))
    fig.update_layout(height=altura, margin=dict(l=0, r=0, t=26, b=0), xaxis_title=titulo_x, yaxis_title=titulo_y,
                      plot_bgcolor="white", paper_bgcolor="white")
    fig.update_yaxes(gridcolor="#ecebe6", rangemode="tozero")
    return fig


def figura_arbol_cascada(analisis, resaltados=(), altura=480):
    """Cascada dibujada por niveles (x = minuto de activacion, y = orden dentro del nivel)."""
    nivel, minuto = analisis["nivel"], analisis["minuto"]
    por_nivel = {}
    for v in analisis["orden"]:
        por_nivel.setdefault(nivel[v], []).append(v)
    pos = {}
    for n, vs in por_nivel.items():
        orden = sorted(vs, key=lambda u: minuto.get(u, 0))
        for i, v in enumerate(orden):
            pos[v] = (minuto.get(v, 0.0) / 60.0, -n * 2.0 - 1.6 * ((i * 0.618) % 1.0))   # dispersion uniforme
    xs, ys = _lineas(pos, [(a[0], a[1]) for a in analisis["aristas"]])
    fig = go.Figure()
    fig.add_trace(go.Scattergl(x=xs, y=ys, mode="lines", line=dict(width=0.6, color=GRIS), hoverinfo="skip",
                               showlegend=False))
    res = set(resaltados)
    raices = set(analisis["raices"])
    nodos = list(pos)
    color = ["#d6336c" if v in res else "#e6b800" if v in raices else "#2a78d6" for v in nodos]
    tam = [13 if v in res or v in raices else 5 for v in nodos]
    fig.add_trace(go.Scattergl(x=[pos[v][0] for v in nodos], y=[pos[v][1] for v in nodos], mode="markers",
                               marker=dict(size=tam, color=color),
                               hovertext=[f"<b>{v}</b><br>minuto {minuto.get(v, 0):.0f} · nivel {nivel[v]}"
                                          f"<br>descendientes: {analisis['descendientes'][v]}" for v in nodos],
                               hoverinfo="text", showlegend=False))
    for nombre, c in (("Origen del rumor", "#e6b800"), ("Desmentir aquí", "#d6336c"), ("Usuario alcanzado", "#2a78d6")):
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", marker=dict(size=9, color=c), name=nombre))
    fig.update_layout(height=altura, margin=dict(l=0, r=0, t=10, b=0), plot_bgcolor="white", paper_bgcolor="white",
                      xaxis=dict(title="Horas desde la publicación", gridcolor="#ecebe6"),
                      yaxis=dict(visible=False), legend=dict(orientation="h", y=1.02, x=0))
    return fig
