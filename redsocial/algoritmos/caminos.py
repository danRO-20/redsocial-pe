"""Cadenas de influencia: Bellman-Ford con a lo mas k saltos y Floyd-Warshall.

Con costo(u, v) = -ln p(u, v), sumar costos equivale a multiplicar probabilidades: el camino de menor
costo es la cadena de contagio mas probable y su probabilidad es exp(-costo).
"""
import math


def bellman_ford_k(nodos, arcos_costo, origenes, k):
    """Programacion dinamica por saltos: d_i(v) = min(d_{i-1}(v), min_u d_{i-1}(u) + w(u, v)).
    Con k = V - 1 es el Bellman-Ford clasico.                                      O(k * E)
    Devuelve (dist, camino) donde camino(v) reconstruye la cadena de a lo mas k saltos."""
    if isinstance(origenes, str):
        origenes = [origenes]
    dist = {v: math.inf for v in nodos}
    for s in origenes:
        dist[s] = 0.0
    niveles = [dict(dist)]
    padres = [{}]                                    # padres[i][v] = (u, i-1) si v mejoro en el nivel i
    for _ in range(max(0, int(k))):
        previo = niveles[-1]
        nueva, padre, cambio = dict(previo), {}, False
        for u, v, w in arcos_costo:
            du = previo.get(u, math.inf)
            if du + w < nueva.get(v, math.inf) - 1e-12:
                nueva[v] = du + w
                padre[v] = u
                cambio = True
        niveles.append(nueva)
        padres.append(padre)
        if not cambio:
            break
    final = niveles[-1]

    def camino(v):
        if v not in final or final[v] == math.inf:
            return []
        ruta, nivel = [v], len(niveles) - 1
        while nivel > 0:
            if v in padres[nivel]:
                v = padres[nivel][v]
                ruta.append(v)
            nivel -= 1
        return ruta[::-1]

    return final, camino


def floyd_warshall(nodos, arcos_costo):
    """Todos los pares de caminos minimos con reconstruccion.                      O(V^3)"""
    nodos = list(nodos)
    idx = {v: i for i, v in enumerate(nodos)}
    n = len(nodos)
    d = [[0.0 if i == j else math.inf for j in range(n)] for i in range(n)]
    sig = [[j if i == j else None for j in range(n)] for i in range(n)]
    for u, v, w in arcos_costo:
        if u in idx and v in idx and w < d[idx[u]][idx[v]]:
            d[idx[u]][idx[v]] = w
            sig[idx[u]][idx[v]] = idx[v]
    for m in range(n):
        dm = d[m]
        for i in range(n):
            dim = d[i][m]
            if dim == math.inf:
                continue
            di, si = d[i], sig[i]
            for j in range(n):
                if dim + dm[j] < di[j]:
                    di[j] = dim + dm[j]
                    si[j] = si[m]
    return d, idx, sig


def lider_local(nodos, arcos_costo):
    """Usuario desde el que la informacion llega, en promedio, con mayor probabilidad al resto del grupo."""
    nodos = list(nodos)
    if len(nodos) < 2:
        return (nodos[0] if nodos else None), 0.0, {}
    d, idx, _ = floyd_warshall(nodos, arcos_costo)
    puntaje = {}
    for v in nodos:
        fila = d[idx[v]]
        puntaje[v] = sum(math.exp(-c) for j, c in enumerate(fila) if j != idx[v] and c < math.inf) / (len(nodos) - 1)
    lider = max(puntaje, key=lambda v: (puntaje[v], v))
    return lider, puntaje[lider], puntaje
