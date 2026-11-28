"""Deteccion de comunidades.

- Divide y venceras: biseccion recursiva guiada por la modularidad (Newman y Girvan, 2004).   ~O((V+E) log V)
- Backtracking (Bron-Kerbosch con pivote y poda): clique maximo = nucleo mas cohesionado.     O(3^(n/3))
- Metricas de calidad: modularidad Q e informacion mutua normalizada (NMI; Danon et al., 2005).

`ady` es un mapeo nodo -> set(vecinos) de un grafo no dirigido.
"""
import math
import random
from collections import defaultdict, deque


def modularidad(ady, particion, m=None):
    """Q = sum_c [ L_c / m - (D_c / 2m)^2 ]."""
    if m is None:
        m = sum(len(ady[v]) for v in ady) / 2
    if m == 0:
        return 0.0
    q = 0.0
    for c in particion:
        cs = set(c)
        L = sum(1 for u in cs for w in ady.get(u, ()) if w in cs) / 2
        D = sum(len(ady.get(u, ())) for u in cs)
        q += L / m - (D / (2 * m)) ** 2
    return q


def _bfs_dist(sub, inicio):
    dist = {inicio: 0}
    cola = deque([inicio])
    while cola:
        u = cola.popleft()
        for w in sub[u]:
            if w not in dist:
                dist[w] = dist[u] + 1
                cola.append(w)
    return dist


def biseccion(ady, nodos, m, rnd):
    """DIVIDIR: (1) doble barrido BFS para hallar dos usuarios lejanos; (2) crecimiento BFS simultaneo
    desde ambos; (3) refinamiento voraz: mover un usuario de lado si aumenta la modularidad."""
    conjunto = set(nodos)
    orden = sorted(conjunto)                          # orden fijo: resultados reproducibles
    sub = {v: sorted(set(ady.get(v, ())) & conjunto) for v in orden}
    d0 = _bfs_dist(sub, rnd.choice(orden))
    a = max(d0, key=d0.get)
    da = _bfs_dist(sub, a)
    b = max(da, key=da.get)
    if a == b:                                        # componente de un solo nodo
        return orden, []
    lado = {a: 0, b: 1}
    cola = deque([a, b])
    while cola:
        u = cola.popleft()
        for w in sub[u]:
            if w not in lado:
                lado[w] = lado[u]
                cola.append(w)
    for v in orden:                                   # nodos no alcanzados: al segundo lado
        lado.setdefault(v, 1)
    grado = {v: len(ady.get(v, ())) for v in orden}
    D = [sum(grado[v] for v in orden if lado[v] == s) for s in (0, 1)]
    for _ in range(20):
        movidos = 0
        for v in rnd.sample(orden, len(orden)):
            s, o = lado[v], 1 - lado[v]
            k_s = sum(1 for w in sub[v] if lado[w] == s)
            k_o = len(sub[v]) - k_s
            kv = grado[v]
            delta = (k_o - k_s) / m - kv * (D[o] - D[s] + kv) / (2 * m * m)
            if delta > 1e-12:
                lado[v] = o
                D[s] -= kv
                D[o] += kv
                movidos += 1
        if movidos == 0:
            break
    return [v for v in orden if lado[v] == 0], [v for v in orden if lado[v] == 1]


def divide_y_venceras(ady, nodos, min_tam=20, semilla=11):
    """Divide cada grupo en dos mientras la division aumente la modularidad (y el grupo sea grande).
    Los nodos aislados quedan como comunidades de un solo usuario."""
    m = sum(len(ady[v]) for v in ady) / 2
    nodos = list(nodos)
    if m == 0 or not nodos:
        return [[v] for v in nodos]
    rnd = random.Random(semilla)
    min_tam = max(2, int(min_tam))

    def resolver(grupo):
        if len(grupo) < 2 * min_tam:                  # caso base: grupo pequeno
            return [grupo]
        A, B = biseccion(ady, grupo, m, rnd)          # dividir
        if not A or not B:
            return [grupo]
        if modularidad(ady, [A, B], m) <= modularidad(ady, [grupo], m):
            return [grupo]                            # dividir no mejora: comunidad final
        return resolver(A) + resolver(B)              # vencer cada mitad y combinar

    con_vecinos = [v for v in nodos if ady.get(v)]
    aislados = [[v] for v in nodos if not ady.get(v)]
    return (resolver(con_vecinos) if con_vecinos else []) + aislados


def nmi(particion_a, particion_b):
    """Informacion mutua normalizada entre dos particiones (sobre los nodos que comparten). Va de 0 a 1."""
    et_a = {v: i for i, c in enumerate(particion_a) for v in c}
    et_b = {v: i for i, c in enumerate(particion_b) for v in c}
    comunes = [v for v in et_a if v in et_b]
    n = len(comunes)
    if n == 0:
        return 0.0
    cont = defaultdict(int)
    na, nb = defaultdict(int), defaultdict(int)
    for v in comunes:
        cont[(et_a[v], et_b[v])] += 1
        na[et_a[v]] += 1
        nb[et_b[v]] += 1
    i_mutua = sum(c / n * math.log(c * n / (na[a] * nb[b])) for (a, b), c in cont.items())
    h_a = -sum(c / n * math.log(c / n) for c in na.values())
    h_b = -sum(c / n * math.log(c / n) for c in nb.values())
    return 2 * i_mutua / (h_a + h_b) if h_a + h_b > 0 else 1.0


def clique_maximo(ady, nodos, max_llamadas=200_000):
    """Bron-Kerbosch con pivote y poda. Devuelve (clique, llamadas, completo).
    Si se alcanza max_llamadas se detiene y devuelve el mejor clique hallado (completo=False)."""
    nodos = set(nodos)
    vec = {v: set(ady.get(v, ())) & nodos for v in nodos}
    mejor, llamadas = [], [0]

    class _Corte(Exception):
        pass

    def expandir(R, P, X):
        llamadas[0] += 1
        if llamadas[0] > max_llamadas:
            raise _Corte
        if not P and not X:
            if len(R) > len(mejor):
                mejor[:] = R
            return
        if len(R) + len(P) <= len(mejor):             # poda: ya no puede superar al mejor
            return
        pivote = max(sorted(P | X), key=lambda u: len(vec[u] & P))
        for v in sorted(P - vec[pivote]):
            if len(R) + len(P) <= len(mejor):
                break
            expandir(R + [v], P & vec[v], X & vec[v])   # elegir v ...
            P.discard(v)                                 # ... y retroceder (backtrack)
            X.add(v)

    try:
        expandir([], set(nodos), set())
        completo = True
    except _Corte:
        completo = False
    return sorted(mejor), llamadas[0], completo
