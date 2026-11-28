"""Analisis de una cascada de rumor para decidir donde publicar el desmentido.

Las aristas de activacion forman un arbol (o un bosque, si se eliminaron usuarios) porque cada usuario se
activa una sola vez. Se obtiene un orden topologico (Kahn) y, en orden inverso, una programacion dinamica
calcula cuantos usuarios descienden de cada nodo:  desc(u) = sum (1 + desc(v)) para cada hijo v.
Los usuarios con mas descendientes y activacion mas temprana son los puntos donde un desmentido corta
mas ramas del rumor.                                                              O(Vc + Ec)
"""
from collections import defaultdict

from .componentes import kahn, niveles_topologicos


def analizar_cascada(aristas):
    """aristas: [(origen, destino, minuto_origen, minuto_destino, tipo)]. Usa solo las de activacion."""
    act = [a for a in aristas if a[4] == "activacion"]
    nodos = list(dict.fromkeys([a[0] for a in act] + [a[1] for a in act]))
    pares = [(a[0], a[1]) for a in act]
    orden = kahn(nodos, pares)
    if orden is None:
        return {"es_dag": False, "nodos": nodos}
    hijos = defaultdict(list)
    tiene_padre = set()
    minuto = {}
    for o, d, mo, md, _ in act:
        hijos[o].append(d)
        tiene_padre.add(d)
        minuto.setdefault(o, mo)
        minuto[d] = md
    desc = {v: 0 for v in orden}
    for u in reversed(orden):                         # PD en orden topologico inverso
        desc[u] = sum(1 + desc[v] for v in hijos[u])
    nivel = niveles_topologicos(orden, pares)
    raices = [v for v in orden if v not in tiene_padre]
    return {"es_dag": True, "nodos": nodos, "orden": orden, "descendientes": desc, "nivel": nivel,
            "minuto": minuto, "raices": raices, "hijos": dict(hijos), "aristas": act,
            "profundidad": max(nivel.values(), default=0)}


def puntos_de_desmentido(analisis, n=5, excluir_raices=True):
    """Usuarios (no semilla) que mas propagaron, priorizando los que lo hicieron antes."""
    if not analisis.get("es_dag"):
        return []
    raices = set(analisis["raices"]) if excluir_raices else set()
    cand = [v for v in analisis["orden"] if v not in raices and analisis["descendientes"][v] > 0]
    cand.sort(key=lambda v: (-analisis["descendientes"][v], analisis["minuto"].get(v, 0.0), v))
    return cand[:n]
