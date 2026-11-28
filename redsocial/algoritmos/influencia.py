"""Seleccion de cuentas semilla para una campania con presupuesto (problema NP-dificil; Kempe et al., 2003).

Alcance esperado sigma(S): se estima con R "mundos vivos" del modelo de Cascada Independiente. En cada mundo,
cada arco u -> v queda activo con probabilidad p (moneda lanzada una sola vez); el alcance de S en ese mundo
es el numero de usuarios alcanzables desde S por arcos activos (BFS). Promediar sobre los mundos equivale a
simular la cascada R veces (Kempe et al., 2003) y, como las monedas son las mismas para todo S, sigma es
monotona y submodular en cada mundo: la evaluacion perezosa de CELF es exacta.

- CELF con presupuesto (Leskovec et al., 2007): dos pasadas voraces (ganancia y ganancia/costo).
                                                   peor caso O(k * n * R * (V + E))
- Mochila 0/1 con a lo mas k cuentas (programacion dinamica): suma alcances individuales.   O(n * k * B)
- Fuerza bruta: todos los subconjuntos factibles (solo para validar en instancias pequenas).
                                                   O(C(n, <=k) * R * (V + E))
"""
from __future__ import annotations

import heapq
import itertools
import math
import random
from collections import defaultdict

import numpy as np


class MundosVivos:
    def __init__(self, ady_prob: dict, R: int = 200, semilla: int = 7):
        self.nodos = list(ady_prob)
        self.indice = {u: i for i, u in enumerate(self.nodos)}
        orig, dest, prob = [], [], []
        for u, vecinos in ady_prob.items():
            for v, p in vecinos:
                if v in self.indice:
                    orig.append(self.indice[u])
                    dest.append(self.indice[v])
                    prob.append(p)
        self.R = max(1, int(R))
        orig, dest, prob = np.array(orig, dtype=np.int64), np.array(dest, dtype=np.int64), np.array(prob)
        rng = np.random.default_rng(semilla)
        self.mundos = []
        for _ in range(self.R):
            vivos = rng.random(len(prob)) < prob if len(prob) else np.zeros(0, dtype=bool)
            ady = defaultdict(list)
            for o, d in zip(orig[vivos].tolist(), dest[vivos].tolist()):
                ady[o].append(d)
            self.mundos.append(ady)
        self.evaluaciones = 0

    def _alcanzables(self, ady, semillas):
        visto = set(semillas)
        pila = list(visto)
        while pila:
            u = pila.pop()
            for w in ady.get(u, ()):
                if w not in visto:
                    visto.add(w)
                    pila.append(w)
        return visto

    def alcance(self, semillas) -> float:
        """sigma(S): usuarios alcanzados en promedio (incluye a las semillas)."""
        self.evaluaciones += 1
        ids = [self.indice[s] for s in semillas if s in self.indice]
        if not ids:
            return 0.0
        return sum(len(self._alcanzables(m, ids)) for m in self.mundos) / self.R

    def probabilidad_por_usuario(self, semillas) -> dict:
        """Fraccion de mundos en que cada usuario recibe el mensaje."""
        ids = [self.indice[s] for s in semillas if s in self.indice]
        cuenta = defaultdict(int)
        for m in self.mundos:
            for v in self._alcanzables(m, ids):
                cuenta[v] += 1
        return {self.nodos[v]: c / self.R for v, c in cuenta.items()}


def celf_presupuesto(mundos: MundosVivos, candidatos, costo: dict, presupuesto: float, k: int):
    """Dos pasadas voraces perezosas; cada una agrega una cuenta solo si su tarifa cabe en el presupuesto.
    Devuelve dict con semillas, alcance, gasto, criterio ganador y evaluaciones de sigma."""
    candidatos = [c for c in dict.fromkeys(candidatos) if costo[c] <= presupuesto]
    inicio = mundos.evaluaciones
    base = {c: mundos.alcance([c]) for c in candidatos}
    soluciones = []
    for criterio in ("ganancia", "ganancia/costo"):
        prioridad = (lambda g, c: g) if criterio == "ganancia" else (lambda g, c: g / costo[c])
        heap = [(-prioridad(base[c], c), c, 0, base[c]) for c in candidatos]
        heapq.heapify(heap)
        S, gasto, valor = [], 0, 0.0
        while heap and len(S) < k:
            _, c, ronda, g = heapq.heappop(heap)
            if gasto + costo[c] > presupuesto:        # no cabe: se descarta
                continue
            if ronda == len(S):                       # ganancia vigente: se elige (voraz)
                S.append(c)
                gasto += costo[c]
                valor += g
            else:                                     # ganancia desactualizada: se recalcula
                g = mundos.alcance(S + [c]) - valor
                heapq.heappush(heap, (-prioridad(g, c), c, len(S), g))
        soluciones.append({"semillas": S, "alcance": valor, "gasto": gasto, "criterio": criterio})
    mejor = max(soluciones, key=lambda s: (s["alcance"], -s["gasto"]))
    mejor = dict(mejor)
    mejor["evaluaciones"] = mundos.evaluaciones - inicio
    mejor["pasadas"] = soluciones
    return mejor


def por_grado(mundos: MundosVivos, candidatos, grado: dict, costo: dict, presupuesto: float, k: int):
    """Referencia ingenua: elegir por mayor numero de seguidores/contactos mientras alcance el presupuesto."""
    S, gasto = [], 0
    for c in sorted(dict.fromkeys(candidatos), key=lambda c: (-grado[c], c)):
        if len(S) < k and gasto + costo[c] <= presupuesto:
            S.append(c)
            gasto += costo[c]
    return {"semillas": S, "alcance": mundos.alcance(S), "gasto": gasto}


def mochila(valor: dict, costo: dict, presupuesto: float, k: int, paso: int = 10):
    """Mochila 0/1 con a lo mas k objetos: maximiza la SUMA de alcances individuales sin pasar el presupuesto.
    Ignora que las audiencias se solapan; se usa como cota ingenua para contrastar."""
    items = [c for c in valor if costo[c] <= presupuesto]
    B = int(presupuesto // paso)
    k = max(0, int(k))
    NEG = -1.0
    tabla = [[NEG] * (B + 1) for _ in range(k + 1)]   # tabla[j][b]: mejor valor con j objetos y costo b
    tabla[0][0] = 0.0
    eleccion = {}
    for i, c in enumerate(items):
        w = math.ceil(costo[c] / paso)
        for j in range(min(k, i + 1), 0, -1):
            fila_ant, fila = tabla[j - 1], tabla[j]
            for b in range(B, w - 1, -1):
                if fila_ant[b - w] >= 0 and fila_ant[b - w] + valor[c] > fila[b]:
                    fila[b] = fila_ant[b - w] + valor[c]
                    eleccion[(i, j, b)] = True
    mejor, jb = 0.0, (0, 0)
    for j in range(k + 1):
        for b in range(B + 1):
            if tabla[j][b] > mejor:
                mejor, jb = tabla[j][b], (j, b)
    S, (j, b) = [], jb                                 # reconstruccion hacia atras
    for i in range(len(items) - 1, -1, -1):
        if j > 0 and eleccion.get((i, j, b)):
            S.append(items[i])
            b -= math.ceil(costo[items[i]] / paso)
            j -= 1
    return {"semillas": S[::-1], "valor_estimado": mejor, "gasto": sum(costo[c] for c in S)}


def fuerza_bruta(mundos: MundosVivos, candidatos, costo: dict, presupuesto: float, k: int, max_candidatos=14):
    """Optimo exacto: evalua todos los subconjuntos de hasta k cuentas que caben en el presupuesto."""
    candidatos = list(dict.fromkeys(candidatos))[:max_candidatos]
    mejor = {"semillas": [], "alcance": 0.0, "gasto": 0}
    evaluadas = 0
    for t in range(1, k + 1):
        for combo in itertools.combinations(candidatos, t):
            gasto = sum(costo[c] for c in combo)
            if gasto > presupuesto:
                continue
            evaluadas += 1
            v = mundos.alcance(list(combo))
            if v > mejor["alcance"] + 1e-12:
                mejor = {"semillas": list(combo), "alcance": v, "gasto": gasto}
    mejor["evaluaciones"] = evaluadas
    return mejor


def simular_cascada(ady_prob: dict, semilla: str, rnd: random.Random, multiplicador: float = 1.0,
                    horizonte: float = 24 * 60):
    """Una cascada del modelo de Cascada Independiente con tiempos: cada usuario activado intenta una sola vez
    contagiar a cada contacto con probabilidad p (x multiplicador, p. ej. 1.7 para noticias falsas)."""
    tiempo = {semilla: 0.0}
    aristas = []
    frontera = [semilla]
    while frontera:
        nueva = []
        for u in frontera:
            for v, p in ady_prob.get(u, ()):
                if v not in tiempo and rnd.random() < min(1.0, p * multiplicador):
                    t = tiempo[u] + rnd.expovariate(1 / 60.0)
                    if t <= horizonte:
                        tiempo[v] = t
                        aristas.append((u, v, round(tiempo[u], 1), round(t, 1), "activacion"))
                        nueva.append(v)
        frontera = nueva
    return aristas
