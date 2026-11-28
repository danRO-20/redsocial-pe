"""Validacion de resultados: corrección frente a NetworkX y escalabilidad frente a la complejidad teórica.
NetworkX se usa aqui solo como referencia independiente para verificar las implementaciones propias."""
from __future__ import annotations

import math
import time
from collections import Counter

from .algoritmos import comunidades as com
from .algoritmos import componentes as comp
from .algoritmos import influencia as inf
from .algoritmos.caminos import bellman_ford_k
from .algoritmos.flujo import edmonds_karp
from .algoritmos.mst import kruskal_maximo, prim_maximo
from .algoritmos.recorridos import bfs_niveles, dfs_componentes
from .algoritmos.ufds import componentes_ufds
from .red import RedSocial


def _cronometrar(f, *a, **k):
    t = time.perf_counter()
    r = f(*a, **k)
    return r, time.perf_counter() - t


def _mediana_tiempo(f, *a, repeticiones=3, **k):
    """Mediana de varias ejecuciones: reduce el ruido del sistema operativo en las mediciones."""
    tiempos = sorted(_cronometrar(f, *a, **k)[1] for _ in range(repeticiones))
    return None, tiempos[len(tiempos) // 2]


def _dos_grupos(red: RedSocial):
    """Las dos comunidades mas grandes presentes (o dos mitades de usuarios si no hay comunidades)."""
    c = Counter(red.comunidad(u) for u in red.usuarios if red.comunidad(u) not in ("SIN_COMUNIDAD", "NUEVO"))
    if len(c) >= 2:
        (a, _), (b, _) = c.most_common(2)
        return [u for u in red.usuarios if red.comunidad(u) == a], [u for u in red.usuarios if red.comunidad(u) == b], a, b
    nodos = sorted(red.usuarios)
    mitad = len(nodos) // 2
    return nodos[:mitad], nodos[mitad:], "mitad 1", "mitad 2"


def verificar_contra_networkx(red: RedSocial, umbral_scc: int = 5) -> list:
    """Ejecuta cada algoritmo propio sobre la red ACTUAL y lo compara con NetworkX.
    Devuelve [{prueba, propio, networkx, coincide, tiempo}]."""
    import networkx as nx

    filas = []

    def fila(prueba, propio, ref, t, coincide=None):
        filas.append({"prueba": prueba, "propio": propio, "networkx": ref,
                      "coincide": (propio == ref) if coincide is None else coincide, "tiempo_s": round(t, 4)})

    G = nx.Graph()
    G.add_nodes_from(red.usuarios)
    G.add_weighted_edges_from(red.aristas_amistad())
    D = nx.DiGraph()
    D.add_nodes_from(red.usuarios)
    for o, d, a in red.arcos():
        D.add_edge(o, d, capacity=a.capacidad, costo=a.costo, n=a.interacciones)
    if red.n_usuarios == 0:
        return [{"prueba": "Red vacía", "propio": 0, "networkx": 0, "coincide": True, "tiempo_s": 0}]

    comps, t = _cronometrar(dfs_componentes, red.ady_amistad(), red.nodos)
    fila("Componentes conexas (DFS)", len(comps), nx.number_connected_components(G), t)
    uf, t = _cronometrar(componentes_ufds, red.nodos, red.aristas_amistad())
    fila("Componentes conexas (UFDS)", len(uf), nx.number_connected_components(G), t)

    origen = max(red.usuarios, key=lambda u: (red.grado_salida(u), u))
    dist, t = _cronometrar(bfs_niveles, {u: red.salida[u] for u in red.usuarios}, origen)
    ref = nx.single_source_shortest_path_length(D, origen)
    fila(f"BFS desde {origen} (distancias)", len(dist), len(ref), t, coincide=dist == dict(ref))

    arcos = [(o, d) for o, d, _ in red.arcos(umbral_scc)]
    sccs, t = _cronometrar(comp.kosaraju, red.nodos, arcos)
    H = nx.DiGraph()
    H.add_nodes_from(red.usuarios)
    H.add_edges_from(arcos)
    fila(f"SCC con lazos ≥ {umbral_scc} (Kosaraju)", len(sccs), nx.number_strongly_connected_components(H), t)
    _, dag = comp.condensar(sccs, arcos)
    orden, t = _cronometrar(comp.kahn, list(range(len(sccs))), list(dag))
    pos = {v: i for i, v in enumerate(orden or [])}
    valido = orden is not None and all(pos[a] < pos[b] for a, b in dag)
    fila("Orden topológico de la condensación (Kahn)", "válido" if valido else "inválido",
         "DAG" if nx.is_directed_acyclic_graph(nx.condensation(H)) else "con ciclos", t,
         coincide=valido)

    (arbol, peso), t = _cronometrar(kruskal_maximo, red.nodos, list(red.aristas_amistad()))
    ref_peso = sum(d["weight"] for _, _, d in nx.maximum_spanning_edges(G, weight="weight", data=True)) if G.number_of_edges() else 0
    fila("MST de peso máximo (Kruskal)", peso, int(ref_peso), t)
    if comps:
        gigante = max(comps, key=len)
        sub = {u: {v: w for v, w in red.amigos[u].items()} for u in gigante}
        (_, peso_p), t = _cronometrar(prim_maximo, sub, sorted(gigante)[0])
        Gg = G.subgraph(gigante)
        ref_p = sum(d["weight"] for _, _, d in nx.maximum_spanning_edges(Gg, weight="weight", data=True)) if Gg.number_of_edges() else 0
        fila("Árbol máximo de la componente gigante (Prim)", peso_p, int(ref_p), t)

    A, B, na, nb = _dos_grupos(red)
    if A and B:
        cap = {o: {d: a.capacidad for d, a in red.salida[o].items()} for o in red.usuarios}
        cap["__S__"] = {u: 10 ** 9 for u in A}
        for u in B:
            cap[u] = dict(cap[u])
            cap[u]["__T__"] = 10 ** 9
        (flujo, _, _), t = _cronometrar(edmonds_karp, cap, "__S__", "__T__")
        F = D.copy()
        for u in A:
            F.add_edge("__S__", u, capacity=10 ** 9)
        for u in B:
            F.add_edge(u, "__T__", capacity=10 ** 9)
        fila(f"Flujo máximo {na} → {nb} (Edmonds-Karp)", flujo, nx.maximum_flow_value(F, "__S__", "__T__"), t)

    arcos_costo = [(o, d, a.costo) for o, d, a in red.arcos()]
    (costo, _), t = _cronometrar(bellman_ford_k, red.nodos, arcos_costo, origen, red.n_usuarios)
    ref = nx.single_source_dijkstra_path_length(D, origen, weight="costo")
    ok = all(abs(costo[v] - c) < 1e-9 for v, c in ref.items()) and \
        sum(1 for c in costo.values() if c < math.inf) == len(ref)
    fila(f"Bellman-Ford desde {origen} (costos mínimos)", len(ref), len(ref), t, coincide=ok)

    if A:
        Ga = G.subgraph(A)
        ady = {u: set(Ga[u]) for u in A}
        (clique, _, completo), t = _cronometrar(com.clique_maximo, ady, A)
        ref = max((len(c) for c in nx.find_cliques(Ga)), default=0)
        fila(f"Clique máximo de {na} (backtracking)", len(clique), ref, t)

    ady = {u: set(red.amigos[u]) for u in red.usuarios}
    part, t = _cronometrar(com.divide_y_venceras, ady, red.nodos, 20)
    q = com.modularidad(ady, part)
    q_nx = nx.community.modularity(G, part, weight=None) if G.number_of_edges() else 0.0
    fila("Modularidad de la segmentación (divide y vencerás)", round(q, 4), round(q_nx, 4), t,
         coincide=abs(q - q_nx) < 1e-6)
    return filas


def calidad_voraz(red: RedSocial, presupuesto: int = 3000, k: int = 4, R: int = 200):
    """Razon voraz / optimo (fuerza bruta) sobre las 12 mejores cuentas candidatas."""
    cand = [u for u, at in red.usuarios.items() if at["tipo_cuenta"] in ("creador", "pagina") and red.grado_salida(u)]
    if not cand:
        return None
    mundos = inf.MundosVivos(red.ady_flujo_prob(), R=R)
    costo = {u: red.tarifa(u) for u in cand}
    base = {u: mundos.alcance([u]) for u in cand}
    top = sorted(cand, key=lambda u: -base[u])[:12]
    fb, t_fb = _cronometrar(inf.fuerza_bruta, mundos, top, costo, presupuesto, k)
    vz, t_vz = _cronometrar(inf.celf_presupuesto, mundos, top, costo, presupuesto, k)
    return {"optimo": fb["alcance"], "voraz": vz["alcance"], "razon": vz["alcance"] / fb["alcance"] if fb["alcance"] else 1,
            "eval_fb": fb["evaluaciones"], "eval_voraz": vz["evaluaciones"], "t_fb": t_fb, "t_voraz": t_vz}


def escalabilidad(red: RedSocial, tamanos=(250, 500, 1000, 1500, 2100), R: int = 100) -> list:
    """Tiempos de cada tecnica en subredes crecientes (orden BFS desde la cuenta con mas alcance)."""
    if red.n_usuarios == 0:
        return []
    ady = red.ady_amistad()
    inicio = max(red.usuarios, key=lambda u: (len(red.amigos[u]), u))
    dist = bfs_niveles(ady, inicio)
    orden = sorted(red.usuarios, key=lambda u: (dist.get(u, 10 ** 6), u))
    filas = []
    for n in sorted({min(t, red.n_usuarios) for t in tamanos}):
        sub = red.subred(orden[:n])
        V, E_a, E_f = sub.n_usuarios, sub.n_amistades, sub.n_arcos
        fila = {"usuarios": V, "amistades": E_a, "arcos": E_f}
        _, fila["BFS"] = _mediana_tiempo(bfs_niveles, sub.ady_amistad(), sorted(sub.usuarios)[0])
        _, fila["Kosaraju"] = _mediana_tiempo(comp.kosaraju, sub.nodos, [(o, d) for o, d, _ in sub.arcos(5)])
        adys = {u: set(sub.amigos[u]) for u in sub.usuarios}
        _, fila["Divide y vencerás"] = _mediana_tiempo(com.divide_y_venceras, adys, sub.nodos, 20)
        _, fila["Kruskal"] = _mediana_tiempo(kruskal_maximo, sub.nodos, list(sub.aristas_amistad()))
        A, B, _, _ = _dos_grupos(sub)
        cap = {o: {d: a.capacidad for d, a in sub.salida[o].items()} for o in sub.usuarios}
        cap["__S__"] = {u: 10 ** 9 for u in A}
        for u in B:
            cap[u] = dict(cap[u])
            cap[u]["__T__"] = 10 ** 9
        _, fila["Edmonds-Karp"] = _mediana_tiempo(edmonds_karp, cap, "__S__", "__T__")
        _, fila["Bellman-Ford (k=3)"] = _mediana_tiempo(bellman_ford_k, sub.nodos,
                                                     [(o, d, a.costo) for o, d, a in sub.arcos()], inicio, 3)
        cand = [u for u, at in sub.usuarios.items() if at["tipo_cuenta"] in ("creador", "pagina") and sub.grado_salida(u)]
        if cand:
            def celf():
                mundos = inf.MundosVivos(sub.ady_flujo_prob(), R=R)
                inf.celf_presupuesto(mundos, cand, {u: sub.tarifa(u) for u in cand}, 3000, 5)
            _, fila["CELF (R=%d)" % R] = _mediana_tiempo(celf)
        filas.append(fila)
    return filas
