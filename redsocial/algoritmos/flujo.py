"""Flujo maximo (Ford-Fulkerson con BFS = Edmonds-Karp) y corte minimo.             O(V * E^2)"""
import math
from collections import defaultdict, deque


def edmonds_karp(capacidad, s, t):
    """capacidad: dict u -> dict v -> cap. Devuelve (flujo maximo, arcos del corte minimo, iteraciones)."""
    if s == t:
        raise ValueError("La fuente y el sumidero deben ser distintos.")
    residual = defaultdict(dict)
    for u, vecinos in capacidad.items():
        for v, c in vecinos.items():
            residual[u][v] = residual[u].get(v, 0) + c
            residual[v].setdefault(u, 0)
    flujo, iteraciones = 0, 0
    padre = {s: None}
    while True:
        padre = {s: None}
        cola = deque([s])
        while cola and t not in padre:               # BFS: camino de aumento mas corto
            u = cola.popleft()
            for v, c in residual[u].items():
                if c > 0 and v not in padre:
                    padre[v] = u
                    cola.append(v)
        if t not in padre:
            break
        cuello, v = math.inf, t
        while padre[v] is not None:
            cuello = min(cuello, residual[padre[v]][v])
            v = padre[v]
        v = t
        while padre[v] is not None:
            residual[padre[v]][v] -= cuello
            residual[v][padre[v]] += cuello
            v = padre[v]
        flujo += cuello
        iteraciones += 1
    lado_s = set(padre)                               # alcanzables desde s en el residual final
    corte = [(u, v) for u in lado_s for v in capacidad.get(u, {}) if v not in lado_s]
    return flujo, corte, iteraciones
