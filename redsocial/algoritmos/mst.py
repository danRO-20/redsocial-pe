"""Arbol (bosque) de expansion de PESO MAXIMO: esqueleto de los lazos mas fuertes."""
import heapq

from .ufds import UFDS


def kruskal_maximo(nodos, aristas_pesadas):
    """Ordena las aristas de mayor a menor peso y usa UFDS para no formar ciclos.   O(E log E)"""
    uf = UFDS(nodos)
    arbol, total = [], 0
    for a, b, w in sorted(aristas_pesadas, key=lambda x: (-x[2], x[0], x[1])):
        if uf.union(a, b):
            arbol.append((a, b, w))
            total += w
    return arbol, total


def prim_maximo(ady_pesada, raiz):
    """Arbol de peso maximo de la componente de `raiz` con cola de prioridad.          O(E log V)"""
    if raiz not in ady_pesada:
        return [], 0
    en_arbol, arbol, total = {raiz}, [], 0
    heap = [(-w, raiz, v) for v, w in ady_pesada[raiz].items()]
    heapq.heapify(heap)
    while heap:
        w, a, b = heapq.heappop(heap)
        if b in en_arbol:
            continue
        en_arbol.add(b)
        arbol.append((a, b, -w))
        total += -w
        for v, peso in ady_pesada.get(b, {}).items():
            if v not in en_arbol:
                heapq.heappush(heap, (-peso, b, v))
    return arbol, total
