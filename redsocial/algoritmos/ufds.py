"""UFDS (Union-Find) con compresion de caminos y union por rango.     ~O(alfa(n)) por operacion"""
from collections import defaultdict


class UFDS:
    def __init__(self, elementos=()):
        self.padre = {}
        self.rango = {}
        self.conjuntos = 0
        for x in elementos:
            self.agregar(x)

    def agregar(self, x):
        if x not in self.padre:
            self.padre[x] = x
            self.rango[x] = 0
            self.conjuntos += 1

    def find(self, x):
        raiz = x
        while self.padre[raiz] != raiz:
            raiz = self.padre[raiz]
        while self.padre[x] != raiz:                 # compresion de caminos
            self.padre[x], x = raiz, self.padre[x]
        return raiz

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rango[ra] < self.rango[rb]:          # union por rango
            ra, rb = rb, ra
        self.padre[rb] = ra
        if self.rango[ra] == self.rango[rb]:
            self.rango[ra] += 1
        self.conjuntos -= 1
        return True

    def grupos(self):
        g = defaultdict(list)
        for x in self.padre:
            g[self.find(x)].append(x)
        return list(g.values())


def componentes_ufds(nodos, aristas):
    """Componentes conexas uniendo los extremos de cada arista.                    O(E alfa(V))"""
    uf = UFDS(nodos)
    for a, b, *_ in aristas:
        uf.union(a, b)
    return uf.grupos()


def clusters_por_umbral(nodos, aristas_pesadas, umbral):
    """Agrupa usuarios unidos por lazos de peso >= umbral (clustering de enlace simple)."""
    uf = UFDS(nodos)
    for a, b, w in aristas_pesadas:
        if w >= umbral:
            uf.union(a, b)
    return uf.grupos()
