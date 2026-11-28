"""Recorridos en grafos: BFS por niveles y DFS para componentes conexas.        O(V + E)

`ady` es cualquier mapeo nodo -> iterable de vecinos (un set, un dict {vecino: peso} o una lista
de pares (vecino, dato)). Los nodos sin entrada en `ady` se tratan como aislados.
"""
from collections import deque


def _vecinos(ady, u):
    for w in ady.get(u, ()):
        yield w[0] if isinstance(w, tuple) else w


def bfs_niveles(ady, origenes):
    """Distancia en saltos desde uno o varios origenes (BFS multiorigen, cola FIFO)."""
    if isinstance(origenes, str):
        origenes = [origenes]
    dist = {}
    cola = deque()
    for s in origenes:
        if s not in dist:
            dist[s] = 0
            cola.append(s)
    while cola:
        u = cola.popleft()
        for w in _vecinos(ady, u):
            if w not in dist:
                dist[w] = dist[u] + 1
                cola.append(w)
    return dist


def niveles(dist):
    """{nivel: cantidad de nodos} a partir de las distancias del BFS."""
    conteo = {}
    for d in dist.values():
        conteo[d] = conteo.get(d, 0) + 1
    return dict(sorted(conteo.items()))


def dfs_componentes(ady, nodos):
    """Componentes conexas de un grafo no dirigido con DFS iterativo (pila LIFO)."""
    visitado, componentes = set(), []
    for s in nodos:
        if s in visitado:
            continue
        pila, comp = [s], []
        visitado.add(s)
        while pila:
            u = pila.pop()
            comp.append(u)
            for w in _vecinos(ady, u):
                if w not in visitado:
                    visitado.add(w)
                    pila.append(w)
        componentes.append(comp)
    return componentes
