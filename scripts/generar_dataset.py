# -*- coding: utf-8 -*-
"""
generar_dataset.py - Generador del dataset sintetico "RedSocial-PE"
Curso 1ACC0184 Complejidad Algoritmica - TB1 - Caso 7: Redes sociales y comunidades

Por que un dataset sintetico (ver informe, seccion 2.1):
  1) Etica y legalidad: no se recolectan datos personales de usuarios reales
     (Ley N.o 29733 de Proteccion de Datos Personales; Codigo de Etica ACM 1.6).
  2) Validacion: se conoce la particion real de comunidades (ground truth) y los
     influencers, lo que permite medir el acierto de los algoritmos (practica del
     benchmark LFR, Lancichinetti et al., 2008).
  3) Realismo: los parametros se calibran con estadisticas publicadas del grafo
     de Facebook (Ugander et al., 2011; McAuley y Leskovec, 2012).

Modelo generativo (tres capas):
  - AMISTAD (no dirigida): modelo de bloques estocasticos con correccion por
    grado (Karrer y Newman, 2011) + cierre triadico (Holme y Kim, 2002).
  - FLUJO DE INFORMACION (dirigida y ponderada): el arco u->v existe si v
    interactuo (reaccion, comentario o compartido) con publicaciones de u en
    los ultimos 90 dias, o si v sigue a la cuenta u (creador o pagina).
  - CASCADAS: difusion simulada con el modelo de Cascada Independiente
    (Kempe et al., 2003) en tiempo continuo; cada cascada es un DAG.

Salida (carpeta ../Dataset):
  usuarios.csv, comunidades.csv, amistades.csv, flujos_informacion.csv y cascadas.csv
  (las estadisticas descriptivas se calculan con describir_dataset.py)

Ejecucion:  python generar_dataset.py      (reproducible: SEMILLA fija)
"""
import heapq
import math
import os
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
import pandas as pd

SEMILLA = 20261004
rng = np.random.default_rng(SEMILLA)

CARPETA_SALIDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")

# ---------------------------------------------------------------------------
# 1. PARAMETROS DEL MODELO
# ---------------------------------------------------------------------------
# (region, usuarios totales, comunidades, paginas institucionales)
REGIONES = [("Lima", 900, 9, 2), ("Arequipa", 600, 7, 2), ("Trujillo", 600, 7, 2)]

# tema: (edad media, desv. edad, proporcion de mujeres, nivel base de atencion)
TEMAS = {
    "Noticias locales":  (46, 12, 0.48, 0.90),
    "Política local":    (44, 12, 0.42, 0.82),
    "Tecnología":        (29, 7, 0.35, 0.72),
    "Emprendimiento":    (33, 8, 0.52, 0.66),
    "Salud y bienestar": (38, 11, 0.62, 0.60),
    "Fútbol":            (30, 10, 0.30, 0.56),
    "Universidad":       (21, 2.5, 0.52, 0.52),
    "Música urbana":     (23, 4, 0.50, 0.50),
    "Cine y series":     (28, 8, 0.52, 0.46),
    "Gastronomía":       (36, 11, 0.60, 0.46),
    "Videojuegos":       (22, 5, 0.33, 0.42),
    "Moda":              (26, 6, 0.70, 0.42),
    "Viajes y turismo":  (34, 10, 0.56, 0.36),
    "Voluntariado":      (30, 10, 0.60, 0.32),
    "Mascotas":          (35, 11, 0.64, 0.30),
}
TEMAS_OBLIGATORIOS = ["Noticias locales", "Política local", "Universidad"]
BONO_ATENCION_LIMA = 0.10          # centralismo: el contenido de Lima llega mas a regiones

GRADO_MIN, GAMMA, GRADO_MAX = 6, 2.3, 220  # grados de amistad con cola pesada (ley de potencias)
MEZCLA_MEDIA = 0.20                 # fraccion media de amistades fuera de la comunidad (mu)
FRACCION_OTRA_REGION = 0.15         # de las amistades externas, cuantas van a otra region
TASA_CIERRE_TRIADICO = 0.35         # intentos de cerrar triangulos por amistad existente
PROP_CREADORES = 0.03               # creadores de contenido (influencers) entre personas
PERFILES = {"pasivo": (0.25, 0.25, 0.8), "regular": (0.65, 1.0, 1.0), "activo": (0.10, 2.2, 1.3)}
#            perfil: (proporcion, multiplicador de actividad, multiplicador de atencion)

BETA_FLUJO = 0.45                   # intensidad base de la capa de interaccion
R0_OBJETIVO = 0.35                  # numero reproductivo medio de una persona (subcritico)
P_MAX = 0.5                         # tope de la probabilidad de propagacion por arco
HORIZONTE_MIN = 24 * 60             # 24 horas
FECHA_CORTE = date(2026, 9, 30)     # fecha de corte del dataset


def ley_potencias_truncada(n, xmin, xmax, exponente):
    """Muestreo por transformada inversa de P(x) ~ x^-exponente en [xmin, xmax]."""
    u = rng.random(n)
    a = 1.0 - exponente
    return ((xmax ** a - xmin ** a) * u + xmin ** a) ** (1.0 / a)


def repartir_tamanos(total, k, tmin=45, tmax=200):
    """Tamanos de comunidad con cola pesada (como en LFR) que suman exactamente 'total'."""
    crudo = ley_potencias_truncada(k, tmin, tmax, 1.5)
    t = np.maximum(tmin, np.floor(crudo / crudo.sum() * total)).astype(int)
    while t.sum() > total:
        t[np.argmax(t)] -= 1
    while t.sum() < total:
        t[np.argmin(t)] += 1
    return sorted(t.tolist(), reverse=True)


# ---------------------------------------------------------------------------
# 2. COMUNIDADES Y USUARIOS
# ---------------------------------------------------------------------------
def crear_comunidades():
    comunidades = []
    for region, total, k, n_pag in REGIONES:
        tamanos = repartir_tamanos(total - n_pag, k)
        otros = [t for t in TEMAS if t not in TEMAS_OBLIGATORIOS]
        temas = TEMAS_OBLIGATORIOS + list(rng.choice(otros, size=k - len(TEMAS_OBLIGATORIOS), replace=False))
        rng.shuffle(temas)
        for tam, tema in zip(tamanos, temas):
            atencion = TEMAS[tema][3] + rng.normal(0, 0.04) + (BONO_ATENCION_LIMA if region == "Lima" else 0)
            comunidades.append({"id_comunidad": f"C{len(comunidades) + 1:02d}", "region": region,
                                "tema": tema, "tamano": tam, "nivel_atencion": round(float(atencion), 3)})
    return comunidades


def crear_usuarios(comunidades):
    filas = []
    for c in comunidades:
        edad_m, edad_sd, p_mujer, _ = TEMAS[c["tema"]]
        for _ in range(c["tamano"]):
            filas.append({"region": c["region"], "comunidad_ref": c["id_comunidad"], "tema_interes": c["tema"],
                          "tipo_cuenta": "persona", "_edad_m": edad_m, "_edad_sd": edad_sd, "_p_mujer": p_mujer})
    for region, _, _, n_pag in REGIONES:
        for j in range(n_pag):
            tema = "Noticias locales" if j == 0 else "Salud y bienestar"
            filas.append({"region": region, "comunidad_ref": "SIN_COMUNIDAD", "tema_interes": tema,
                          "tipo_cuenta": "pagina", "_edad_m": 0, "_edad_sd": 0, "_p_mujer": 0})
    u = pd.DataFrame(filas)
    n = len(u)

    # Identificadores barajados: el id no revela la comunidad (buena practica de benchmark)
    ids = rng.permutation(n)
    u["id_usuario"] = [f"U{i + 1:04d}" for i in ids]

    personas = np.where(u["tipo_cuenta"] == "persona")[0]
    creadores = rng.choice(personas, size=int(round(PROP_CREADORES * len(personas))), replace=False)
    u.loc[creadores, "tipo_cuenta"] = "creador"
    tipo = u["tipo_cuenta"].to_numpy(dtype=object)

    perfiles = rng.choice(list(PERFILES), size=n, p=[v[0] for v in PERFILES.values()])
    perfiles[tipo != "persona"] = "activo"
    u["perfil_actividad"] = perfiles
    act = np.array([PERFILES[p][1] for p in perfiles]) * rng.lognormal(0, 0.35, n)
    ate = np.array([PERFILES[p][2] for p in perfiles]) * rng.lognormal(0, 0.30, n)
    act[tipo == "creador"] *= 3.5
    act[tipo == "pagina"] *= 5.0
    ate[tipo == "pagina"] = 0.0                      # una pagina no reacciona a usuarios
    u["_actividad"], u["_atencion"] = act, ate

    soc = ley_potencias_truncada(n, GRADO_MIN, GRADO_MAX, GAMMA)
    soc[tipo == "creador"] *= 2.0
    soc[tipo == "pagina"] = 0.0                      # las paginas no tienen "amigos"
    u["_sociabilidad"] = soc

    edad = np.where(tipo == "pagina", 0,
                    np.clip(np.round(rng.normal(u["_edad_m"], np.maximum(u["_edad_sd"], 1))), 16, 75)).astype(int)
    edad[tipo == "creador"] = np.clip(edad[tipo == "creador"], 18, 45)
    u["edad"] = edad
    u["genero"] = np.where(tipo == "pagina", "NA",
                           np.where(rng.random(n) < u["_p_mujer"], "F", "M"))
    # Antiguedad en dias (no puede superar los anos transcurridos desde los 13 anos de edad)
    antig = np.clip(rng.gamma(2.0, 900, n), 30, 5800)
    antig = np.minimum(antig, np.maximum(30, (u["edad"].values - 13) * 365))
    antig[tipo == "pagina"] = rng.integers(1500, 4500, (tipo == "pagina").sum())
    u["antiguedad_dias"] = antig.astype(int)
    u["publicaciones_30d"] = rng.poisson(np.minimum(act * 6, 90))
    return u


# ---------------------------------------------------------------------------
# 3. CAPA DE AMISTAD (grafo no dirigido)
# ---------------------------------------------------------------------------
def muestrear_chung_lu(idx, peso, total_esperado, edad, excluir_misma=None, homofilia=True):
    """Muestrea aristas entre los nodos 'idx' con P(i~j) proporcional a peso_i*peso_j
    (modelo de Chung-Lu / SBM con correccion por grado). Devuelve lista de pares."""
    if len(idx) < 2 or total_esperado <= 0:
        return []
    w = np.outer(peso[idx], peso[idx])
    lg = np.log(peso[idx] + 1.0)                            # asortatividad: grados parecidos se atraen
    w *= np.exp(-np.abs(lg[:, None] - lg[None, :]) / 2.0)
    if homofilia:  # homofilia por edad (Ugander et al., 2011; McPherson et al., 2001)
        w *= np.exp(-np.abs(edad[idx][:, None] - edad[idx][None, :]) / 10.0)
    if excluir_misma is not None:
        g = excluir_misma[idx]
        w[g[:, None] == g[None, :]] = 0.0
    w = np.triu(w, 1)
    s = w.sum()
    if s == 0:
        return []
    p = np.minimum(1.0, w * (total_esperado / s))
    i, j = np.nonzero(rng.random(p.shape) < p)
    return list(zip(idx[i].tolist(), idx[j].tolist()))


def crear_amistades(u, comunidades):
    n = len(u)
    d = u["_sociabilidad"].values
    tipo = u["tipo_cuenta"].to_numpy(dtype=object)
    mezcla = rng.beta(2, 8, n) * (MEZCLA_MEDIA / 0.2)
    mezcla[tipo == "creador"] = np.clip(mezcla[tipo == "creador"] * 1.7, 0, 0.6)  # creadores: mas lazos externos
    k_in, k_ext = d * (1 - mezcla), d * mezcla
    edad = u["edad"].values.astype(float)
    com = u["comunidad_ref"].to_numpy(dtype=object)
    reg = u["region"].to_numpy(dtype=object)
    aristas = set()

    def agregar(pares):
        for a, b in pares:
            if a != b:
                aristas.add((min(a, b), max(a, b)))

    for c in comunidades:                                   # (a) dentro de cada comunidad
        idx = np.where(com == c["id_comunidad"])[0]
        agregar(muestrear_chung_lu(idx, k_in, k_in[idx].sum() / 2, edad, homofilia=False))
    for region, *_ in REGIONES:                             # (b) entre comunidades de la misma region
        idx = np.where((reg == region) & (tipo != "pagina"))[0]
        peso = k_ext * (1 - FRACCION_OTRA_REGION)
        agregar(muestrear_chung_lu(idx, peso, peso[idx].sum() / 2, edad, excluir_misma=com))
    idx = np.where(tipo != "pagina")[0]              # (c) entre regiones (lazos debiles)
    peso = k_ext * FRACCION_OTRA_REGION
    agregar(muestrear_chung_lu(idx, peso, peso[idx].sum() / 2, edad, excluir_misma=reg))

    ady = defaultdict(set)
    for a, b in aristas:
        ady[a].add(b)
        ady[b].add(a)

    # (d) Cierre triadico: "los amigos de mis amigos se vuelven mis amigos" (Holme y Kim, 2002)
    for v in rng.permutation(n):
        vec = list(ady[v])
        if len(vec) < 2:
            continue
        for _ in range(rng.binomial(len(vec), TASA_CIERRE_TRIADICO)):
            a, b = rng.choice(vec, 2, replace=False)
            # el cierre ocurre sobre todo dentro del mismo circulo social
            misma = com[a] == com[b] or (reg[a] == reg[b] and rng.random() < 0.15)
            if b not in ady[a] and misma:
                ady[a].add(b)
                ady[b].add(a)

    # (e) Cuentas nuevas sin amigos y grupos cerrados (componentes pequenas, como en la red real)
    es_persona = tipo == "persona"
    nuevas = rng.choice(np.where(es_persona)[0], size=14, replace=False)
    grupos = []
    for tam in (2, 3, 4, 5):                                # familia / grupo cerrado de una misma comunidad
        c = rng.choice([x["id_comunidad"] for x in comunidades])
        libres = np.setdiff1d(np.where(es_persona & (com == c))[0], np.concatenate([nuevas] + grupos))
        grupos.append(rng.choice(libres, size=tam, replace=False))
    for v in np.concatenate([nuevas] + grupos):
        for w in list(ady[v]):
            ady[w].discard(v)
        ady[v].clear()
    u.loc[nuevas, "antiguedad_dias"] = rng.integers(3, 45, len(nuevas))
    for g in grupos:
        for a in g:
            for b in g:
                if a < b:
                    ady[a].add(b)
                    ady[b].add(a)
    return ady


# ---------------------------------------------------------------------------
# 4. CAPA DE FLUJO DE INFORMACION (grafo dirigido y ponderado)
# ---------------------------------------------------------------------------
def crear_flujos(u, ady, comunidades):
    n = len(u)
    act, ate = u["_actividad"].values, u["_atencion"].values
    com, reg = u["comunidad_ref"].to_numpy(dtype=object), u["region"].to_numpy(dtype=object)
    nivel = {c["id_comunidad"]: c["nivel_atencion"] for c in comunidades}
    nivel["SIN_COMUNIDAD"] = 1.0
    arcos = {}  # (origen, destino) -> [interacciones, tipo_vinculo]

    for a in range(n):
        for b in ady[a]:                                    # cada direccion de la amistad por separado
            if com[a] == com[b]:
                f_dir, f_int = 1.0, 1.0
            else:                                           # la atencion fluye de comunidades "altas" a "bajas"
                baja = nivel[com[a]] >= nivel[com[b]]
                if reg[a] == reg[b]:
                    f_dir, f_int = (0.70, 0.45) if baja else (0.06, 0.0)
                else:
                    f_dir, f_int = (0.50, 0.35) if baja else (0.03, 0.0)
            comunes = len(ady[a] & ady[b])                  # embebimiento del vinculo
            lam = BETA_FLUJO * act[a] * ate[b] * (1 + 0.08 * comunes) * f_dir
            if rng.random() < 1 - math.exp(-lam):
                # Lazos fuertes dentro del grupo y debiles entre grupos (Granovetter, 1973; Onnela et al., 2007);
                # el flujo "de retorno" hacia comunidades de mayor atencion es esporadico (lazo debil).
                intensidad = 1.6 * math.sqrt(act[a]) * ate[b] * (1 + 0.15 * comunes) * f_int if f_int else 0.1
                arcos[(a, b)] = [1 + int(rng.poisson(min(30.0, intensidad))), "amistad"]

    # Seguidores (no amigos) de creadores y paginas
    tipo = u["tipo_cuenta"].to_numpy(dtype=object)
    for s in np.where(tipo != "persona")[0]:
        es_pagina = tipo[s] == "pagina"
        if es_pagina:
            n_seg = int(np.clip(rng.lognormal(math.log(260), 0.35), 150, 520))
            mezcla = [0.0, 0.80 if reg[s] != "Lima" else 0.70]
        else:
            n_seg = int(np.clip(rng.lognormal(math.log(110), 0.55), 35, 420))
            mezcla = [0.55, 0.30]
        cand = np.array([v for v in range(n) if v != s and v not in ady[s] and tipo[v] != "pagina"])
        misma_com = com[cand] == com[s]
        misma_reg = (reg[cand] == reg[s]) & ~misma_com
        otra_reg = reg[cand] != reg[s]
        p = np.where(misma_com, mezcla[0] / max(misma_com.sum(), 1), 0.0)
        p += np.where(misma_reg, mezcla[1] / max(misma_reg.sum(), 1), 0.0)
        p += np.where(otra_reg, (1 - mezcla[0] - mezcla[1]) / max(otra_reg.sum(), 1), 0.0)
        p *= ate[cand] + 0.05                               # usuarios atentos siguen mas cuentas
        p /= p.sum()
        for f in rng.choice(cand, size=min(n_seg, len(cand)), replace=False, p=p):
            nicho = 1.0 if com[f] == com[s] else 0.3           # fuera de su nicho, el seguidor interactua poco
            arcos[(s, f)] = [1 + int(rng.poisson(nicho * ate[f])), "seguidor"]
            if not es_pagina and rng.random() < 0.03:      # el creador a veces reacciona a su seguidor
                arcos[(f, s)] = [1 + int(rng.poisson(1.0)), "seguidor"]
    return arcos


def calibrar_p0(arcos, tipos):
    """Busqueda binaria de p0 para que el numero reproductivo medio de una persona
    (suma de probabilidades de sus arcos de salida) sea R0_OBJETIVO < 1: asi la mayoria de
    cascadas se extingue pronto, como en las redes reales (Goel et al., 2012)."""
    por_origen = defaultdict(list)
    for (a, _), (inter, _) in arcos.items():
        por_origen[a].append(inter)
    personas = [v for v in range(len(tipos)) if tipos[v] == "persona"]
    lo, hi = 1e-4, 0.2
    for _ in range(50):
        p0 = (lo + hi) / 2
        r0 = np.mean([sum(min(P_MAX, 1 - (1 - p0) ** k) for k in por_origen[v]) for v in personas])
        lo, hi = (p0, hi) if r0 < R0_OBJETIVO else (lo, p0)
    return round((lo + hi) / 2, 5)


def atributos_arcos(arcos, p0):
    filas = []
    for (a, b), (inter, tipo) in arcos.items():
        p = min(P_MAX, 1 - (1 - p0) ** inter)               # cada interaccion = oportunidad de repropagar
        filas.append((a, b, tipo, inter, round(p, 4), int(math.ceil(inter / 3)), round(-math.log(p), 4)))
    return pd.DataFrame(filas, columns=["origen", "destino", "tipo_vinculo", "interacciones_90d",
                                        "prob_propagacion", "capacidad_mensual", "costo_influencia"])


# ---------------------------------------------------------------------------
# 5. CASCADAS DE PROPAGACION (Cascada Independiente en tiempo continuo)
# ---------------------------------------------------------------------------
def simular_cascadas(u, flujos):
    salida = defaultdict(list)
    entrada = defaultdict(list)
    for r in flujos.itertuples(index=False):
        salida[r.origen].append((r.destino, r.prob_propagacion))
        entrada[r.destino].append(r.origen)
    ate = u["_atencion"].values
    tipos = u["tipo_cuenta"].to_numpy(dtype=object)
    candidatos = {
        "pagina": np.where(tipos == "pagina")[0],
        "creador": np.where(tipos == "creador")[0],
        "persona": np.array([v for v in np.where(tipos == "persona")[0] if len(salida[v]) >= 8]),
    }
    cuota = [("pagina", 12), ("creador", 22), ("persona", 16)]
    temas_pagina = ["Salud y bienestar", "Noticias locales", "Política local"]
    filas, id_cascada = [], 0
    for tipo, cantidad in cuota:
        creadas, intentos = 0, 0
        while creadas < cantidad and intentos < 500:
            intentos += 1
            semilla = int(rng.choice(candidatos[tipo]))
            veracidad = "falsa" if rng.random() < 0.30 else "verificada"
            mult = 1.7 if veracidad == "falsa" else 1.0     # lo falso se comparte ~70 % mas (Vosoughi et al., 2018)
            tema = rng.choice(temas_pagina) if tipo == "pagina" else u.at[semilla, "tema_interes"]
            activo = {}
            cola = [(0.0, semilla, -1)]
            while cola:                                     # Dijkstra sobre retardos aleatorios
                t, v, padre = heapq.heappop(cola)
                if v in activo or t > HORIZONTE_MIN:
                    continue
                activo[v] = (t, padre)
                for w, p in salida[v]:
                    if w not in activo and rng.random() < min(0.95, p * mult):
                        retardo = rng.exponential(90.0 / (0.3 + ate[w]))
                        heapq.heappush(cola, (t + retardo, w, v))
            if len(activo) < 4:                             # solo cascadas observables (>= 3 compartidos)
                continue
            id_cascada += 1
            creadas += 1
            for v, (t, padre) in activo.items():
                if padre < 0:
                    continue
                filas.append((id_cascada, semilla, tema, veracidad, padre, v, activo[padre][0], t, "activacion"))
                expos = sorted((activo[x][0], x) for x in entrada[v] if x in activo and x != padre and activo[x][0] < t)
                for tx, x in expos[:2]:                     # otras exposiciones previas (multi-padre)
                    filas.append((id_cascada, semilla, tema, veracidad, x, v, tx, t, "exposicion"))
    df = pd.DataFrame(filas, columns=["id_cascada", "id_semilla", "tema", "veracidad", "origen", "destino",
                                      "minuto_origen", "minuto_destino", "tipo_arista"])
    df["minuto_origen"] = df["minuto_origen"].round(1)
    df["minuto_destino"] = df["minuto_destino"].round(1)
    return df


# ---------------------------------------------------------------------------
# 6. ENSAMBLE, ATRIBUTOS DERIVADOS Y GUARDADO
# ---------------------------------------------------------------------------
def main():
    os.makedirs(CARPETA_SALIDA, exist_ok=True)
    comunidades = crear_comunidades()
    u = crear_usuarios(comunidades)
    ady = crear_amistades(u, comunidades)
    arcos = crear_flujos(u, ady, comunidades)
    p0 = calibrar_p0(arcos, u["tipo_cuenta"].to_numpy(dtype=object))
    flujos = atributos_arcos(arcos, p0)
    cascadas = simular_cascadas(u, flujos)

    n = len(u)
    grado = np.array([len(ady[v]) for v in range(n)])
    seguidores = flujos[flujos.tipo_vinculo == "seguidor"].groupby("origen").size()
    siguiendo = flujos[flujos.tipo_vinculo == "seguidor"].groupby("destino").size()
    recibidas = flujos.groupby("origen")["interacciones_90d"].sum()
    realizadas = flujos.groupby("destino")["interacciones_90d"].sum()
    alcance = flujos.groupby("origen").size()
    u["num_amigos"] = grado
    u["seguidores"] = [int(seguidores.get(v, 0)) for v in range(n)]
    u["siguiendo"] = [int(siguiendo.get(v, 0)) for v in range(n)]
    u["interacciones_recibidas_90d"] = [int(recibidas.get(v, 0)) for v in range(n)]
    u["interacciones_realizadas_90d"] = [int(realizadas.get(v, 0)) for v in range(n)]
    base = {"persona": (10, 0.5), "creador": (30, 2.0), "pagina": (80, 1.5)}
    u["tarifa_campania_soles"] = [int(round((base[t][0] + base[t][1] * alcance.get(v, 0)) / 10.0) * 10)
                                  for v, t in enumerate(u["tipo_cuenta"])]

    # Traducir indices internos a identificadores publicos
    idmap = dict(enumerate(u["id_usuario"]))
    amistades = []
    antig = u["antiguedad_dias"].values
    for a in range(n):
        for b in ady[a]:
            if a < b:
                inter = arcos.get((a, b), [0])[0] + arcos.get((b, a), [0])[0]
                dias = int(rng.integers(0, max(1, min(antig[a], antig[b]))))  # despues de que ambos se unieran
                anio = (FECHA_CORTE - timedelta(days=dias)).year
                amistades.append((idmap[a], idmap[b], anio, inter))
    amistades = pd.DataFrame(amistades, columns=["usuario_a", "usuario_b", "anio_inicio", "interacciones_90d"])
    for col in ["origen", "destino"]:
        flujos[col] = flujos[col].map(idmap)
    for col in ["id_semilla", "origen", "destino"]:
        cascadas[col] = cascadas[col].map(idmap)

    columnas = ["id_usuario", "tipo_cuenta", "region", "comunidad_ref", "tema_interes", "perfil_actividad",
                "edad", "genero", "antiguedad_dias", "publicaciones_30d", "num_amigos", "seguidores",
                "siguiendo", "interacciones_recibidas_90d", "interacciones_realizadas_90d", "tarifa_campania_soles"]
    usuarios = u[columnas].sort_values("id_usuario").reset_index(drop=True)
    usuarios["edad"] = usuarios["edad"].astype("Int64")
    usuarios.loc[usuarios.tipo_cuenta == "pagina", "edad"] = pd.NA   # la edad no aplica a paginas
    pd.DataFrame(comunidades).to_csv(os.path.join(CARPETA_SALIDA, "comunidades.csv"), index=False, encoding="utf-8-sig")
    usuarios.to_csv(os.path.join(CARPETA_SALIDA, "usuarios.csv"), index=False, encoding="utf-8-sig")
    amistades.sort_values(["usuario_a", "usuario_b"]).to_csv(os.path.join(CARPETA_SALIDA, "amistades.csv"),
                                                              index=False, encoding="utf-8-sig")
    flujos.sort_values(["origen", "destino"]).to_csv(os.path.join(CARPETA_SALIDA, "flujos_informacion.csv"),
                                                      index=False, encoding="utf-8-sig")
    cascadas.to_csv(os.path.join(CARPETA_SALIDA, "cascadas.csv"), index=False, encoding="utf-8-sig")
    print(f"p0 calibrado = {p0}")
    print(f"Usuarios: {len(usuarios)} | Amistades: {len(amistades)} | Arcos de flujo: {len(flujos)} | "
          f"Filas de cascadas: {len(cascadas)} ({cascadas.id_cascada.nunique()} cascadas)")


if __name__ == "__main__":
    main()
