"""Casos de uso del aplicativo (modulos M1 a M6). Cada servicio:
  1. valida sus parametros contra la red ACTUAL (que pudo ser editada),
  2. invoca a los algoritmos propios y mide su tiempo,
  3. calcula metricas de calidad y redacta una interpretacion para el usuario no tecnico.
Ningun servicio lanza excepciones hacia la interfaz: ante un error devuelve Resultado(ok=False, error=...).
"""
from __future__ import annotations

import functools
import math
import random
import time
import traceback
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .algoritmos import cascadas as cas
from .algoritmos import comunidades as com
from .algoritmos import componentes as comp
from .algoritmos import influencia as inf
from .algoritmos.caminos import bellman_ford_k, lider_local
from .algoritmos.flujo import edmonds_karp
from .algoritmos.mst import kruskal_maximo, prim_maximo
from .algoritmos.recorridos import bfs_niveles, dfs_componentes, niveles
from .algoritmos.ufds import clusters_por_umbral, componentes_ufds
from .red import SIN_COMUNIDAD, ErrorRed, RedSocial

INF = 10 ** 9


@dataclass
class Resultado:
    ok: bool = True
    tecnica: str = ""
    complejidad: str = ""
    tiempo: float = 0.0
    datos: dict = field(default_factory=dict)
    interpretacion: list = field(default_factory=list)
    advertencias: list = field(default_factory=list)
    error: str | None = None


def servicio(tecnica: str, complejidad: str):
    """Mide el tiempo y convierte cualquier excepcion en un Resultado con mensaje de error."""
    def decorador(funcion):
        @functools.wraps(funcion)
        def envoltura(*args, **kwargs):
            inicio = time.perf_counter()
            try:
                r = funcion(*args, **kwargs)
            except ErrorRed as e:
                r = Resultado(ok=False, error=str(e))
            except Exception as e:                    # defensa final: la interfaz nunca debe caerse
                r = Resultado(ok=False, error=f"Error inesperado ({type(e).__name__}): {e}",
                              datos={"traza": traceback.format_exc()})
            r.tiempo = time.perf_counter() - inicio
            r.tecnica = r.tecnica or tecnica
            r.complejidad = r.complejidad or complejidad
            return r
        return envoltura
    return decorador


def _ady_sets(red: RedSocial) -> dict:
    return {u: set(red.amigos.get(u, ())) for u in red.usuarios}


def _n(x) -> str:
    """Numero con espacio como separador de miles (2 100)."""
    return f"{x:,}".replace(",", " ")


def _predominante(valores):
    c = Counter(v for v in valores if v not in (None, "", SIN_COMUNIDAD, "NUEVO"))
    if not c:
        return "-", 0.0
    v, n = c.most_common(1)[0]
    return v, n / max(1, len(valores))


# ====================================================================== resumen del dataset
@servicio("DFS y UFDS (componentes conexas)", "O(V + E) y O(E·α(V))")
def resumen(red: RedSocial) -> Resultado:
    if red.n_usuarios == 0:
        raise ErrorRed("La red no tiene usuarios. Restaure el dataset original desde el Editor de la red.")
    ady = red.ady_amistad()
    comps = dfs_componentes(ady, red.nodos)
    comps_uf = componentes_ufds(red.nodos, red.aristas_amistad())
    gigante = max(comps, key=len)
    tipos = Counter(at["tipo_cuenta"] for at in red.usuarios.values())
    regiones = Counter(at["region"] for at in red.usuarios.values())
    grados = [len(v) for v in ady.values()]
    d = {"usuarios": red.n_usuarios, "amistades": red.n_amistades, "arcos": red.n_arcos,
         "cascadas": len(red.cascadas), "componentes": len(comps), "componentes_ufds": len(comps_uf),
         "gigante": len(gigante), "pct_gigante": 100 * len(gigante) / red.n_usuarios,
         "densidad": red.densidad(), "grado_medio": sum(grados) / len(grados), "grado_max": max(grados),
         "tipos": dict(tipos), "regiones": dict(regiones), "componentes_lista": comps}
    r = Resultado(datos=d)
    r.interpretacion.append(f"La red tiene {_n(d['usuarios'])} usuarios, {_n(d['amistades'])} amistades y "
                            f"{_n(d['arcos'])} conexiones por donde fluye la información.")
    r.interpretacion.append(f"El {d['pct_gigante']:.1f} % de los usuarios está conectado en un solo bloque; "
                            f"hay {d['componentes'] - 1} grupos o usuarios aislados que una campaña no alcanzaría "
                            f"por amistad.")
    if len(comps) != len(comps_uf):
        r.advertencias.append("DFS y UFDS no coinciden en el numero de componentes (revise la red).")
    return r


# ====================================================================== M1 segmentos (divide y venceras)
@servicio("Divide y vencerás (bisección por modularidad) + backtracking (Bron-Kerbosch)",
          "≈O((V+E) log V); O(3^(n/3)) por segmento")
def segmentar(red: RedSocial, min_tam: int = 20, umbral_ufds: int = 12, con_nucleos: bool = True) -> Resultado:
    if red.n_usuarios < 2 or red.n_amistades == 0:
        raise ErrorRed("Se necesitan al menos dos usuarios con amistades para segmentar la audiencia.")
    if not 2 <= int(min_tam) <= 500:
        raise ErrorRed("El tamaño mínimo de comunidad debe estar entre 2 y 500.")
    ady = _ady_sets(red)
    t0 = time.perf_counter()
    segmentos = com.divide_y_venceras(ady, red.nodos, min_tam=min_tam)
    t_dyv = time.perf_counter() - t0
    reales = [s for s in segmentos if len(s) > 1]
    aislados = [s[0] for s in segmentos if len(s) == 1]
    m = red.n_amistades
    q = com.modularidad(ady, reales, m)
    real = red.particion_real()
    q_real = com.modularidad(ady, real, m) if real else None
    t0 = time.perf_counter()
    grupos_uf = clusters_por_umbral(red.nodos, red.aristas_amistad(), umbral_ufds)
    t_uf = time.perf_counter() - t0
    nmi_uf = com.nmi(real, grupos_uf) if real else None
    nmi = com.nmi(real, segmentos) if real else None        # ambas particiones cubren a todos los usuarios
    filas = []
    for i, s in enumerate(sorted(reales, key=len, reverse=True), start=1):
        reg, pr = _predominante([red.region(u) for u in s])
        tema, pt = _predominante([red.usuarios[u].get("tema_interes") for u in s])
        ref, pref = _predominante([red.comunidad(u) for u in s])
        fila = {"segmento": f"S{i:02d}", "usuarios": len(s), "region": reg, "pct_region": round(100 * pr),
                "tema": tema, "pct_tema": round(100 * pt), "comunidad_ref": ref, "coincidencia": round(100 * pref),
                "miembros": sorted(s)}
        if con_nucleos:
            nucleo, llamadas, completo = com.clique_maximo(ady, s, max_llamadas=60_000)
            fila.update({"nucleo": len(nucleo), "miembros_nucleo": nucleo, "nucleo_exacto": completo})
        filas.append(fila)
    r = Resultado(datos={"segmentos": filas, "aislados": aislados, "modularidad": q, "modularidad_real": q_real,
                         "nmi": nmi, "nmi_ufds": nmi_uf, "grupos_ufds": sum(1 for g in grupos_uf if len(g) > 1), "t_dyv": t_dyv,
                         "t_ufds": t_uf, "umbral_ufds": umbral_ufds,
                         "grupos_ufds_5": sum(1 for g in grupos_uf if len(g) >= 5)})
    r.interpretacion.append(f"La audiencia se divide en {len(reales)} segmentos (modularidad Q = {q:.3f}; "
                            "valores sobre 0.3 indican grupos bien definidos).")
    if nmi is not None:
        r.interpretacion.append(f"Coinciden con las comunidades reales en un {100 * nmi:.1f} % (NMI); UFDS con "
                                f"umbral {umbral_ufds} logra {100 * (nmi_uf or 0):.1f} %, por eso se usa divide y "
                                "vencerás para segmentar.")
    if filas:
        f = filas[0]
        r.interpretacion.append(f"El segmento más grande ({f['usuarios']} usuarios) es de {f['region']} y su tema "
                                f"principal es {f['tema']}: conviene adaptar el mensaje a ese interés.")
    if aislados:
        r.advertencias.append(f"{len(aislados)} usuarios no tienen amistades y quedaron fuera de los segmentos.")
    if con_nucleos and any(not f.get("nucleo_exacto", True) for f in filas):
        r.advertencias.append("En algún segmento el núcleo se acotó por tiempo (backtracking con límite de llamadas).")
    return r


# ====================================================================== M2 camaras de eco
@servicio("SCC (Kosaraju) + orden topológico (Kahn) sobre la condensación", "O(V + E)")
def camaras_de_eco(red: RedSocial, umbral: int = 5, min_tam: int = 5) -> Resultado:
    if red.n_usuarios == 0:
        raise ErrorRed("La red no tiene usuarios.")
    if not 1 <= int(umbral) <= 50:
        raise ErrorRed("El umbral de lazo fuerte debe estar entre 1 y 50 interacciones.")
    arcos = [(o, d) for o, d, a in red.arcos(umbral)]
    sccs = comp.kosaraju(red.nodos, arcos)
    comp_de, dag = comp.condensar(sccs, arcos)
    camaras = sorted([i for i, c in enumerate(sccs) if len(c) >= min_tam], key=lambda i: -len(sccs[i]))
    nombre = {i: f"E{j:02d}" for j, i in enumerate(camaras, start=1)}
    # flujo entre camaras (agregando los arcos de la condensacion)
    entre = defaultdict(int)
    for (a, b), n in dag.items():
        if a in nombre and b in nombre:
            entre[(nombre[a], nombre[b])] += n
    orden = comp.kahn(list(nombre.values()), list(entre)) or list(nombre.values())
    nivel = comp.niveles_topologicos(orden, list(entre))
    sale = Counter(a for a, _ in entre)
    llega = Counter(b for _, b in entre)
    filas = []
    for i in camaras:
        miembros = sccs[i]
        ref, pureza = _predominante([red.comunidad(u) for u in miembros])
        reg, _ = _predominante([red.region(u) for u in miembros])
        tema, _ = _predominante([red.usuarios[u].get("tema_interes") for u in miembros])
        n = nombre[i]
        rol = ("aislada" if not sale[n] and not llega[n] else "fuente" if not llega[n]
               else "sumidero" if not sale[n] else "intermedia")
        filas.append({"camara": n, "usuarios": len(miembros), "region": reg, "tema": tema,
                      "comunidad_ref": ref, "pureza": round(pureza, 2), "nivel": nivel.get(n, 0), "rol": rol,
                      "miembros": sorted(miembros)})
    cubiertos = sum(f["usuarios"] for f in filas)
    r = Resultado(datos={"camaras": filas, "flujos": [{"de": a, "a": b, "arcos": n} for (a, b), n in entre.items()],
                         "orden": orden, "n_scc": len(sccs), "cubiertos": cubiertos, "umbral": umbral,
                         "arcos_fuertes": len(arcos)})
    if not filas:
        r.interpretacion.append(f"Con lazos de al menos {umbral} interacciones no se forman cámaras de eco de "
                                f"{min_tam} o más usuarios. Pruebe un umbral menor.")
        return r
    pureza = sum(f["pureza"] * f["usuarios"] for f in filas) / cubiertos
    r.interpretacion.append(f"Hay {len(filas)} cámaras de eco con {cubiertos} usuarios "
                            f"({100 * cubiertos / red.n_usuarios:.1f} %): grupos donde la información circula "
                            f"entre todos sus miembros. Pureza media {pureza:.2f}.")
    aisl = [f["camara"] for f in filas if f["rol"] in ("aislada", "sumidero")]
    if aisl:
        r.interpretacion.append(f"{len(aisl)} cámaras no reenvían a otras (sumideros o aisladas): "
                                "un mensaje no saldría de ellas por sí solo; conviene llegarles directamente.")
    fuentes = [f["camara"] for f in filas if f["rol"] == "fuente"]
    if fuentes:
        r.interpretacion.append(f"Las cámaras fuente ({', '.join(fuentes[:5])}) emiten hacia las demás: publicar "
                                "ahí primero aprovecha el orden topológico del flujo.")
    return r


# ====================================================================== M3 campania con presupuesto
_MUNDOS: dict = {}


def mundos_vivos(red: RedSocial, R: int = 200, semilla: int = 7) -> inf.MundosVivos:
    """Se reutilizan mientras la red no cambie (la clave incluye la version de la red)."""
    clave = (id(red), red.version, R, semilla)
    if clave not in _MUNDOS:
        if len(_MUNDOS) > 6:
            _MUNDOS.clear()
        _MUNDOS[clave] = inf.MundosVivos(red.ady_flujo_prob(), R=R, semilla=semilla)
    return _MUNDOS[clave]


@servicio("Voraz CELF con presupuesto (ganancia marginal y ganancia/costo)", "O(k·n·R·(V+E)) peor caso")
def campania(red: RedSocial, presupuesto: int = 3000, k: int = 5, regiones=None, tipos=("creador", "pagina"),
             R: int = 200, validar_fuerza_bruta: bool = False) -> Resultado:
    presupuesto, k, R = int(presupuesto), int(k), int(R)
    if presupuesto <= 0:
        raise ErrorRed("El presupuesto debe ser mayor que cero.")
    if not 1 <= k <= 20:
        raise ErrorRed("El número de cuentas k debe estar entre 1 y 20.")
    if not 20 <= R <= 2000:
        raise ErrorRed("Las simulaciones R deben estar entre 20 y 2000.")
    tipos = tuple(tipos or ())
    if not tipos:
        raise ErrorRed("Elija al menos un tipo de cuenta candidata.")
    regiones = tuple(regiones or ())
    cand = [u for u, at in red.usuarios.items() if at["tipo_cuenta"] in tipos
            and (not regiones or at["region"] in regiones) and red.grado_salida(u) > 0]
    if not cand:
        raise ErrorRed("No hay cuentas candidatas con esos filtros (o ninguna tiene seguidores).")
    costo = {u: red.tarifa(u) for u in cand}
    if min(costo.values()) > presupuesto:
        raise ErrorRed(f"El presupuesto no alcanza para ninguna cuenta (la más barata cuesta S/ {min(costo.values())}).")
    mundos = mundos_vivos(red, R)
    sol = inf.celf_presupuesto(mundos, cand, costo, presupuesto, k)
    grado = {u: red.grado_salida(u) for u in cand}
    ref_grado = inf.por_grado(mundos, cand, grado, costo, presupuesto, k)
    base = {u: mundos.alcance([u]) for u in cand}
    moch = inf.mochila(base, costo, presupuesto, k)
    moch["alcance"] = mundos.alcance(moch["semillas"]) if moch["semillas"] else 0.0
    datos = {"solucion": sol, "grado": ref_grado, "mochila": moch, "candidatas": len(cand), "R": R,
             "probabilidad": mundos.probabilidad_por_usuario(sol["semillas"]),
             "detalle": [{"cuenta": u, "tipo": red.usuarios[u]["tipo_cuenta"], "region": red.region(u),
                          "tema": red.usuarios[u].get("tema_interes"), "tarifa": costo[u],
                          "seguidores_y_contactos": grado[u], "alcance_individual": round(base[u], 1)}
                         for u in sol["semillas"]]}
    if validar_fuerza_bruta:
        top = sorted(cand, key=lambda u: -base[u])[:12]
        datos["fuerza_bruta"] = inf.fuerza_bruta(mundos, top, costo, presupuesto, min(k, 4))
        datos["voraz_pequeno"] = inf.celf_presupuesto(mundos, top, costo, presupuesto, min(k, 4))
    r = Resultado(datos=datos)
    if not sol["semillas"]:
        r.interpretacion.append("Ninguna combinación cabe en el presupuesto.")
        return r
    cpu = sol["gasto"] / sol["alcance"] if sol["alcance"] else math.inf
    datos["costo_por_usuario"] = cpu
    r.interpretacion.append(f"Con S/ {_n(sol['gasto'])} se espera llegar a unas {sol['alcance']:.0f} personas "
                            f"(S/ {cpu:.2f} por persona), contratando {len(sol['semillas'])} cuentas.")
    if ref_grado["semillas"] and ref_grado["alcance"] > 0:
        cpu_g = ref_grado["gasto"] / ref_grado["alcance"]
        r.interpretacion.append(f"Elegir por número de seguidores llegaría a {ref_grado['alcance']:.0f} personas "
                                f"(S/ {cpu_g:.2f} por persona): el voraz considera la audiencia NUEVA de cada cuenta.")
    if moch["semillas"]:
        r.interpretacion.append(f"La mochila (PD) promete {moch['valor_estimado']:.0f} personas, pero en la simulación "
                                f"llega a {moch['alcance']:.0f}: suma audiencias que se repiten.")
    if validar_fuerza_bruta and datos["fuerza_bruta"]["alcance"] > 0:
        razon = datos["voraz_pequeno"]["alcance"] / datos["fuerza_bruta"]["alcance"]
        datos["razon_optimo"] = razon
        r.interpretacion.append(f"Validación: en las 12 mejores candidatas el voraz logra el {100 * razon:.1f} % del "
                                f"óptimo exacto ({datos['voraz_pequeno']['evaluaciones']} evaluaciones frente a "
                                f"{datos['fuerza_bruta']['evaluaciones']} de la fuerza bruta).")
    return r


# ====================================================================== M4 alcance y cadenas de influencia
@servicio("BFS por niveles + Bellman-Ford con k saltos (costo −ln p)", "O(V + E) y O(k·E)")
def alcance(red: RedSocial, origenes, k: int = 3, umbral: float = 0.01, R: int = 200) -> Resultado:
    origenes = [o for o in dict.fromkeys(origenes or [])]
    if not origenes:
        raise ErrorRed("Elija al menos una cuenta de origen.")
    red.exigir(*origenes)
    k = int(k)
    if not 1 <= k <= 10:
        raise ErrorRed("El número de saltos k debe estar entre 1 y 10.")
    if not 0 < float(umbral) < 1:
        raise ErrorRed("El umbral de probabilidad debe estar entre 0 y 1.")
    ady = {u: red.salida.get(u, {}) for u in red.usuarios}
    dist = bfs_niveles(ady, origenes)
    arcos_costo = [(o, d, a.costo) for o, d, a in red.arcos()]
    costo, camino = bellman_ford_k(red.nodos, arcos_costo, origenes, k)
    cadenas = []
    for v, c in costo.items():
        if v in origenes or c == math.inf:
            continue
        p = math.exp(-c)
        if p >= umbral:
            ruta = camino(v)
            cadenas.append({"destino": v, "probabilidad": round(p, 4), "saltos": len(ruta) - 1,
                            "region": red.region(v), "cadena": " → ".join(ruta)})
    cadenas.sort(key=lambda x: (-x["probabilidad"], x["destino"]))
    esperado = mundos_vivos(red, R).alcance(origenes)
    por_region = Counter(red.region(v) for v in dist if v not in origenes)
    r = Resultado(datos={"niveles": niveles(dist), "alcanzables": len(dist) - len(origenes), "cadenas": cadenas,
                         "esperado": esperado, "por_region": dict(por_region), "dist": dist})
    r.interpretacion.append(f"La información puede llegar (por algún camino) a {len(dist) - len(origenes)} usuarios, "
                            f"pero en promedio solo alcanza a {esperado:.0f} (simulación de {R} escenarios).")
    r.interpretacion.append(f"{len(cadenas)} usuarios la reciben con probabilidad ≥ {100 * umbral:.1f} % en a lo más "
                            f"{k} saltos: es la audiencia realista sin pagar más difusión.")
    if cadenas:
        r.interpretacion.append(f"La cadena más probable es {cadenas[0]['cadena']} "
                                f"({100 * cadenas[0]['probabilidad']:.1f} %).")
    return r


@servicio("Floyd-Warshall dentro de una comunidad", "O(V³) con V ≤ 250")
def lider_de_comunidad(red: RedSocial, comunidad: str) -> Resultado:
    miembros = [u for u in red.usuarios if red.comunidad(u) == comunidad]
    if len(miembros) < 2:
        raise ErrorRed("La comunidad necesita al menos dos usuarios.")
    if len(miembros) > 250:
        raise ErrorRed("Floyd-Warshall es O(V³): se limita a comunidades de hasta 250 usuarios.")
    conj = set(miembros)
    arcos = [(o, d, a.costo) for o in miembros for d, a in red.salida[o].items() if d in conj]
    lider, puntaje, todos = lider_local(miembros, arcos)
    top = sorted(todos.items(), key=lambda x: -x[1])[:5]
    r = Resultado(datos={"lider": lider, "puntaje": puntaje, "top": top, "miembros": len(miembros)})
    r.interpretacion.append(f"En {comunidad}, {lider} es el líder local: su contenido llega en promedio con "
                            f"probabilidad {100 * puntaje:.2f} % a cada miembro.")
    return r


# ====================================================================== M5 puentes (flujo maximo)
def _grupo(red: RedSocial, tipo: str, valor) -> list:
    if tipo == "comunidad":
        return [u for u in red.usuarios if red.comunidad(u) == valor]
    if tipo == "region":
        return [u for u in red.usuarios if red.region(u) == valor]
    if tipo == "usuarios":
        red.exigir(*valor)
        return list(dict.fromkeys(valor))
    raise ErrorRed(f"Tipo de grupo desconocido: {tipo}")


@servicio("Flujo máximo (Edmonds-Karp) y corte mínimo; esqueleto con Kruskal (MST máximo)", "O(V·E²) y O(E log E)")
def puentes(red: RedSocial, tipo: str, origen, destino) -> Resultado:
    A, B = _grupo(red, tipo, origen), _grupo(red, tipo, destino)
    if not A or not B:
        raise ErrorRed("El grupo de origen o de destino no tiene usuarios.")
    if set(A) & set(B):
        raise ErrorRed("El origen y el destino deben ser grupos distintos (sin usuarios en común).")
    cap = {o: {d: a.capacidad for d, a in red.salida[o].items()} for o in red.usuarios}
    cap["__FUENTE__"] = {u: INF for u in A}
    for u in B:
        cap[u] = dict(cap[u])
        cap[u]["__SUMIDERO__"] = INF
    flujo, corte, iteraciones = edmonds_karp(cap, "__FUENTE__", "__SUMIDERO__")
    corte = [(o, d) for o, d in corte if not o.startswith("__") and not d.startswith("__")]
    tipos_corte = Counter("misma región" if red.region(o) == red.region(d) else "entre regiones" for o, d in corte)
    conj = set(A) | set(B)
    aristas = [(a, b, w) for a, b, w in red.aristas_amistad() if a in conj and b in conj]
    arbol, peso = kruskal_maximo(sorted(conj), aristas)
    sub = {u: {v: w for v, w in red.amigos[u].items() if v in conj} for u in conj}
    mayor = set(max(dfs_componentes(sub, sorted(conj)), key=len))      # Prim recorre una sola componente
    _, peso_prim = prim_maximo({u: sub[u] for u in mayor}, sorted(mayor)[0])
    peso_kruskal_mayor = sum(w for a, b, w in arbol if a in mayor)
    puentes_amistad = [(a, b, w) for a, b, w in arbol if (a in A) != (b in A)]
    r = Resultado(datos={"flujo": flujo, "corte": [{"origen": o, "destino": d, "region_origen": red.region(o),
                                                    "region_destino": red.region(d),
                                                    "capacidad": red.salida[o][d].capacidad} for o, d in corte],
                         "tipos_corte": dict(tipos_corte), "iteraciones": iteraciones, "A": A, "B": B,
                         "arbol": arbol, "peso_arbol": peso, "peso_prim": peso_prim,
                         "peso_kruskal_mayor": peso_kruskal_mayor,
                         "puentes_amistad": puentes_amistad})
    if flujo == 0:
        r.interpretacion.append("No existe ningún camino de información del origen al destino: el mensaje no "
                                "llegaría sin una nueva conexión o una publicación directa en el destino.")
        return r
    r.interpretacion.append(f"Del origen al destino pueden pasar como máximo {flujo} publicaciones al mes.")
    r.interpretacion.append(f"El cuello de botella son {len(corte)} conexiones ({tipos_corte.get('entre regiones', 0)} "
                            "unen regiones distintas): reforzar esos vínculos aumenta la difusión entre los grupos.")
    if puentes_amistad:
        a, b, w = max(puentes_amistad, key=lambda x: x[2])
        r.interpretacion.append(f"En el esqueleto de amistades más fuertes (Kruskal), el puente principal es {a} – {b} "
                                f"({w} interacción{'es' if w != 1 else ''}).")
    return r


# ====================================================================== M6 rumores
@servicio("Orden topológico (Kahn) + PD sobre el árbol de la cascada", "O(Vc + Ec)")
def rumor(red: RedSocial, id_cascada=None, semilla_simulada: str | None = None, n_puntos: int = 5,
          semilla_rnd: int = 13) -> Resultado:
    if semilla_simulada:
        red.exigir(semilla_simulada)
        aristas = inf.simular_cascada(red.ady_flujo_prob(), semilla_simulada, random.Random(semilla_rnd),
                                      multiplicador=1.7)
        titulo = f"Rumor simulado desde {semilla_simulada} (red actual, p × 1.7)"
        raiz = semilla_simulada
    else:
        if id_cascada not in red.cascadas:
            raise ErrorRed("Elija una cascada existente.")
        c = red.cascadas[id_cascada]
        aristas = c["aristas"]
        titulo = f"Cascada {id_cascada} ({c['veracidad']}, {c['tema']})"
        raiz = c["semilla"]
    if not aristas:
        r = Resultado(datos={"titulo": titulo, "vacia": True})
        r.interpretacion.append("La publicación no llegó a nadie (o sus usuarios fueron eliminados): no hay rumor "
                                "que contener.")
        return r
    a = cas.analizar_cascada(aristas)
    if not a["es_dag"]:
        raise ErrorRed("La cascada tiene un ciclo y no es un DAG válido.")
    puntos = cas.puntos_de_desmentido(a, n=int(n_puntos))
    cubiertos = set()
    for p in puntos:                                   # usuarios del rumor que dejarian de recibirlo
        pila = list(a["hijos"].get(p, []))
        while pila:
            v = pila.pop()
            if v not in cubiertos:
                cubiertos.add(v)
                pila.extend(a["hijos"].get(v, []))
    total = len(a["nodos"])
    filas = [{"usuario": p, "descendientes": a["descendientes"][p], "minuto": round(a["minuto"].get(p, 0.0), 1),
              "nivel": a["nivel"][p], "region": red.region(p) if red.existe(p) else "-"} for p in puntos]
    r = Resultado(datos={"titulo": titulo, "analisis": a, "puntos": filas, "cubiertos": len(cubiertos),
                         "total": total, "raiz": raiz, "aristas": aristas})
    r.interpretacion.append(f"El rumor llegó a {total} usuarios en {a['profundidad']} niveles de reenvío.")
    if filas:
        r.interpretacion.append(f"Publicar el desmentido primero en {', '.join(f['usuario'] for f in filas)} cortaría "
                                f"{len(cubiertos)} reenvíos posteriores ({100 * len(cubiertos) / total:.1f} % de la "
                                "cascada).")
    if len(a["raices"]) > 1:
        r.advertencias.append(f"La cascada quedó dividida en {len(a['raices'])} ramas porque se eliminaron usuarios.")
    return r
