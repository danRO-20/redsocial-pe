"""Componentes fuertemente conexas (Kosaraju), condensacion, orden topologico (Kahn) y PD sobre un DAG.

Kosaraju y Kahn son recorridos del grafo (dos DFS y un BFS por grados de entrada).  O(V + E)
"""
from collections import defaultdict, deque


def kosaraju(nodos, arcos):
    """SCC con dos DFS iterativos: orden de finalizacion en G y recorrido en el grafo invertido."""
    sal, ent = defaultdict(list), defaultdict(list)
    for a, b in arcos:
        sal[a].append(b)
        ent[b].append(a)
    visitado, orden = set(), []
    for s in nodos:                                   # paso 1: DFS y orden de finalizacion
        if s in visitado:
            continue
        visitado.add(s)
        pila = [(s, iter(sal[s]))]
        while pila:
            u, it = pila[-1]
            avanzo = False
            for w in it:
                if w not in visitado:
                    visitado.add(w)
                    pila.append((w, iter(sal[w])))
                    avanzo = True
                    break
            if not avanzo:
                pila.pop()
                orden.append(u)
    asignado, sccs = set(), []
    for s in reversed(orden):                         # pasos 2-3: DFS en el grafo invertido
        if s in asignado:
            continue
        comp, pila = [], [s]
        asignado.add(s)
        while pila:
            u = pila.pop()
            comp.append(u)
            for w in ent[u]:
                if w not in asignado:
                    asignado.add(w)
                    pila.append(w)
        sccs.append(comp)
    return sccs


def condensar(sccs, arcos):
    """DAG de componentes: un nodo por SCC y un arco (con su cantidad de arcos originales) entre ellas."""
    comp_de = {v: i for i, c in enumerate(sccs) for v in c}
    dag = defaultdict(int)
    for a, b in arcos:
        ca, cb = comp_de[a], comp_de[b]
        if ca != cb:
            dag[(ca, cb)] += 1
    return comp_de, dict(dag)


def kahn(nodos, arcos):
    """Orden topologico por grados de entrada. Devuelve None si el grafo tiene ciclos."""
    grado_ent = {v: 0 for v in nodos}
    sal = defaultdict(list)
    for a, b in arcos:
        sal[a].append(b)
        grado_ent[b] = grado_ent.get(b, 0) + 1
        grado_ent.setdefault(a, 0)
    cola = deque(v for v in grado_ent if grado_ent[v] == 0)
    orden = []
    while cola:
        u = cola.popleft()
        orden.append(u)
        for w in sal[u]:
            grado_ent[w] -= 1
            if grado_ent[w] == 0:
                cola.append(w)
    return orden if len(orden) == len(grado_ent) else None


def niveles_topologicos(orden, arcos):
    """PD en orden topologico: nivel(v) = camino mas largo desde una fuente."""
    sal = defaultdict(list)
    for a, b in arcos:
        sal[a].append(b)
    nivel = {v: 0 for v in orden}
    for u in orden:
        for w in sal[u]:
            nivel[w] = max(nivel[w], nivel[u] + 1)
    return nivel
