"""Correccion de cada algoritmo propio frente a NetworkX y frente a casos pequenos resueltos a mano."""
import math

import networkx as nx

from redsocial import validacion
from redsocial.algoritmos import cascadas, comunidades, componentes, influencia
from redsocial.algoritmos.caminos import bellman_ford_k, floyd_warshall
from redsocial.algoritmos.flujo import edmonds_karp
from redsocial.algoritmos.mst import kruskal_maximo, prim_maximo
from redsocial.algoritmos.recorridos import bfs_niveles, dfs_componentes
from redsocial.algoritmos.ufds import UFDS


def test_todas_las_verificaciones_coinciden_con_networkx(red):
    filas = validacion.verificar_contra_networkx(red)
    fallos = [f for f in filas if not f["coincide"]]
    assert not fallos, fallos


def test_bfs_y_dfs_casos_pequenos():
    ady = {"a": {"b"}, "b": {"a", "c"}, "c": {"b"}, "d": set()}
    assert bfs_niveles(ady, "a") == {"a": 0, "b": 1, "c": 2}
    assert sorted(map(sorted, dfs_componentes(ady, ady))) == [["a", "b", "c"], ["d"]]
    assert bfs_niveles(ady, ["a", "c"]) == {"a": 0, "c": 0, "b": 1}


def test_ufds():
    uf = UFDS("abcde")
    assert uf.union("a", "b") and uf.union("c", "d") and not uf.union("b", "a")
    assert uf.conjuntos == 3 and uf.find("a") == uf.find("b")


def test_kosaraju_y_kahn():
    arcos = [(1, 2), (2, 3), (3, 1), (3, 4), (4, 5), (5, 4)]
    sccs = sorted(map(sorted, componentes.kosaraju([1, 2, 3, 4, 5], arcos)))
    assert sccs == [[1, 2, 3], [4, 5]]
    assert componentes.kahn([1, 2, 3], [(1, 2), (2, 3)]) == [1, 2, 3]
    assert componentes.kahn([1, 2], [(1, 2), (2, 1)]) is None


def test_mst_kruskal_igual_a_prim():
    aristas = [("a", "b", 4), ("b", "c", 1), ("a", "c", 3), ("c", "d", 2)]
    arbol, peso = kruskal_maximo("abcd", aristas)
    ady = {"a": {"b": 4, "c": 3}, "b": {"a": 4, "c": 1}, "c": {"b": 1, "a": 3, "d": 2}, "d": {"c": 2}}
    assert peso == 9 == prim_maximo(ady, "a")[1] and len(arbol) == 3


def test_flujo_maximo_y_corte():
    cap = {"s": {"a": 3, "b": 2}, "a": {"t": 2, "b": 1}, "b": {"t": 3}}
    flujo, corte, _ = edmonds_karp(cap, "s", "t")
    assert flujo == 5 and sum(cap[u][v] for u, v in corte) == 5


def test_bellman_ford_respeta_k_saltos_y_floyd():
    arcos = [("a", "b", 1.0), ("b", "c", 1.0), ("a", "c", 5.0)]
    d1, camino1 = bellman_ford_k("abc", arcos, "a", 1)
    d2, camino2 = bellman_ford_k("abc", arcos, "a", 2)
    assert d1["c"] == 5.0 and camino1("c") == ["a", "c"]
    assert d2["c"] == 2.0 and camino2("c") == ["a", "b", "c"]
    d, idx, _ = floyd_warshall("abc", arcos)
    assert d[idx["a"]][idx["c"]] == 2.0


def test_bellman_ford_k_saltos_en_la_red(red):
    origen = "U0524"
    arcos = [(o, d, a.costo) for o, d, a in red.arcos()]
    dist, camino = bellman_ford_k(red.nodos, arcos, origen, 3)
    for v, c in dist.items():
        if c < math.inf and v != origen:
            ruta = camino(v)
            assert len(ruta) - 1 <= 3
            assert abs(sum(red.salida[a][b].costo for a, b in zip(ruta, ruta[1:])) - c) < 1e-9


def test_divide_y_venceras_y_clique(red):
    ady = {u: set(red.amigos[u]) for u in red.usuarios}
    part = comunidades.divide_y_venceras(ady, red.nodos, 20)
    assert sorted(u for p in part for u in p) == sorted(red.usuarios)      # particion completa y sin repetidos
    assert comunidades.nmi(red.particion_real(), part) > 0.85
    G = nx.Graph([(a, b) for a, b, _ in red.aristas_amistad()])
    miembros = [u for u in red.usuarios if red.comunidad(u) == "C10"]
    clique, _, completo = comunidades.clique_maximo(ady, miembros)
    assert completo and all(G.has_edge(a, b) for i, a in enumerate(clique) for b in clique[i + 1:])


def test_voraz_cerca_del_optimo(red):
    r = validacion.calidad_voraz(red)
    assert r["razon"] >= 0.95 and r["eval_voraz"] < r["eval_fb"]


def test_mochila_respeta_presupuesto_y_k():
    valor = {"a": 10.0, "b": 9.0, "c": 8.0, "d": 1.0}
    costo = {"a": 50, "b": 30, "c": 30, "d": 10}
    sol = influencia.mochila(valor, costo, 60, 2)
    assert sol["gasto"] <= 60 and len(sol["semillas"]) <= 2 and sol["valor_estimado"] == 17.0


def test_cascada_pd_descendientes():
    aristas = [("r", "a", 0, 1, "activacion"), ("r", "b", 0, 2, "activacion"), ("a", "c", 1, 3, "activacion"),
               ("a", "d", 1, 4, "activacion"), ("x", "c", 0, 3, "exposicion")]
    an = cascadas.analizar_cascada(aristas)
    assert an["es_dag"] and an["descendientes"] == {"r": 4, "a": 2, "b": 0, "c": 0, "d": 0}
    assert cascadas.puntos_de_desmentido(an, 1) == ["a"]
