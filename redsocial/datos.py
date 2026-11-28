"""Carga, validacion y exportacion del dataset RedSocial-PE (cinco archivos CSV)."""
from __future__ import annotations

import io
import math
import os
import zipfile

import pandas as pd

from .red import SIN_COMUNIDAD, Arco, ErrorRed, RedSocial

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETAS_CANDIDATAS = [os.path.join(RAIZ, "data"), os.path.join(RAIZ, "..", "Dataset"), os.path.join(RAIZ, "Dataset")]
ARCHIVOS = ("usuarios.csv", "amistades.csv", "flujos_informacion.csv", "cascadas.csv", "comunidades.csv")
COLUMNAS = {
    "usuarios.csv": {"id_usuario", "tipo_cuenta", "region", "comunidad_ref", "tema_interes", "tarifa_campania_soles"},
    "amistades.csv": {"usuario_a", "usuario_b", "interacciones_90d"},
    "flujos_informacion.csv": {"origen", "destino", "tipo_vinculo", "interacciones_90d"},
    "cascadas.csv": {"id_cascada", "id_semilla", "tema", "veracidad", "origen", "destino", "minuto_origen",
                     "minuto_destino", "tipo_arista"},
    "comunidades.csv": {"id_comunidad", "region", "tema", "tamano", "nivel_atencion"},
}


def carpeta_por_defecto() -> str:
    for c in CARPETAS_CANDIDATAS:
        if all(os.path.exists(os.path.join(c, a)) for a in ARCHIVOS):
            return os.path.abspath(c)
    raise FileNotFoundError("No se encontro el dataset (carpeta data/ o Dataset/ con los cinco CSV).")


def _leer(fuente, nombre: str) -> pd.DataFrame:
    if isinstance(fuente, dict):                 # archivos subidos desde la interfaz: {nombre: bytes}
        if nombre not in fuente:
            raise ErrorRed(f"Falta el archivo {nombre}.")
        df = pd.read_csv(io.BytesIO(fuente[nombre]), encoding="utf-8-sig")
    else:
        df = pd.read_csv(os.path.join(fuente, nombre), encoding="utf-8-sig")
    faltan = COLUMNAS[nombre] - set(df.columns)
    if faltan:
        raise ErrorRed(f"{nombre}: faltan las columnas {', '.join(sorted(faltan))}.")
    return df


def cargar(fuente=None) -> RedSocial:
    """Construye la red desde una carpeta (o un dict de archivos subidos). Las filas que rompen las reglas
    (usuarios inexistentes, duplicados, lazos consigo mismo) se descartan en lugar de detener la carga."""
    fuente = fuente or carpeta_por_defecto()
    red = RedSocial()
    usuarios = _leer(fuente, "usuarios.csv")
    if usuarios.id_usuario.duplicated().any():
        raise ErrorRed("usuarios.csv tiene identificadores repetidos.")
    for fila in usuarios.to_dict("records"):
        u = str(fila["id_usuario"])
        at = {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in fila.items()}
        at["id_usuario"] = u
        at["comunidad_ref"] = at.get("comunidad_ref") or SIN_COMUNIDAD
        red.usuarios[u] = at
        red.amigos[u], red.salida[u], red.entrada[u] = {}, {}, {}

    for c in _leer(fuente, "comunidades.csv").to_dict("records"):
        red.comunidades[str(c["id_comunidad"])] = c

    for a, b, w in _leer(fuente, "amistades.csv")[["usuario_a", "usuario_b", "interacciones_90d"]].itertuples(index=False):
        a, b = str(a), str(b)
        if a in red.usuarios and b in red.usuarios and a != b:
            red.amigos[a][b] = red.amigos[b][a] = int(w)

    f = _leer(fuente, "flujos_informacion.csv")
    for o, d, tipo, n in f[["origen", "destino", "tipo_vinculo", "interacciones_90d"]].itertuples(index=False):
        o, d = str(o), str(d)
        if o in red.usuarios and d in red.usuarios and o != d and d not in red.salida[o] and int(n) >= 1:
            arco = Arco(int(n), "amistad" if d in red.amigos[o] else "seguidor")
            red.salida[o][d] = arco
            red.entrada[d][o] = arco

    cas = _leer(fuente, "cascadas.csv")
    for fila in cas.itertuples(index=False):
        c = red.cascadas.setdefault(int(fila.id_cascada), {"semilla": str(fila.id_semilla), "tema": fila.tema,
                                                            "veracidad": fila.veracidad, "aristas": []})
        if str(fila.origen) in red.usuarios and str(fila.destino) in red.usuarios:
            c["aristas"].append((str(fila.origen), str(fila.destino), float(fila.minuto_origen),
                                 float(fila.minuto_destino), fila.tipo_arista))

    red.posiciones = calcular_posiciones(red, fuente)
    return red


# ---------------------------------------------------------------------- disposicion del dibujo
def calcular_posiciones(red: RedSocial, fuente=None) -> dict:
    """Usa data/posiciones.csv si existe; si no, una disposicion por region y comunidad
    (cada comunidad con un layout de fuerzas propio). Solo sirve para dibujar."""
    if isinstance(fuente, str):
        ruta = os.path.join(fuente, "posiciones.csv")
        if os.path.exists(ruta):
            p = pd.read_csv(ruta)
            pos = {str(u): (float(x), float(y)) for u, x, y in p[["id_usuario", "x", "y"]].itertuples(index=False)}
            if all(u in pos for u in red.usuarios):
                return {u: pos[u] for u in red.usuarios}
    return disposicion_por_comunidad(red)


def disposicion_por_comunidad(red: RedSocial) -> dict:
    import networkx as nx                      # solo para dibujar (layout de fuerzas)

    anclas = {"Lima": (-2.3, 0.0), "Arequipa": (1.75, -1.35), "Trujillo": (1.75, 1.35)}
    miembros: dict = {}
    for u in sorted(red.usuarios):
        miembros.setdefault(red.comunidad(u), []).append(u)
    pos = {}
    for region, (ax0, ay0) in anclas.items():
        coms = sorted((c for c, at in red.comunidades.items() if at["region"] == region and c in miembros),
                      key=lambda c: -red.comunidades[c]["nivel_atencion"])
        radios = {c: 0.034 * math.sqrt(len(miembros[c])) for c in coms}
        perimetro = sum(2 * r + 0.10 for r in radios.values()) or 1.0
        R = perimetro / (2 * math.pi)
        ang = 0.0
        for c in coms:
            r = radios[c]
            ang += (r + 0.05) / R
            cx, cy = ax0 + R * math.cos(ang), ay0 + R * math.sin(ang)
            ang += (r + 0.05) / R
            H = nx.Graph()
            H.add_nodes_from(miembros[c])
            H.add_edges_from((a, b) for a in miembros[c] for b in red.amigos[a] if b in H and a < b)
            ph = nx.spring_layout(H, seed=1, iterations=150)
            normas = sorted(math.hypot(x, y) for x, y in ph.values())
            escala = normas[int(0.9 * (len(normas) - 1))] if normas else 1.0   # robusta: ignora aislados
            escala = escala or 1.0
            for v, (x, y) in ph.items():
                f = min(1.0, 1.15 * escala / max(math.hypot(x, y), 1e-9))     # los aislados quedan en el borde
                pos[v] = (cx + r * x * f / escala, cy + r * y * f / escala)
    resto = [u for u in sorted(red.usuarios) if u not in pos]   # paginas y usuarios sin comunidad
    for i, u in enumerate(resto):
        pos[u] = (-3.3 + 0.17 * (i % 12), -2.0 - 0.25 * (i // 12))
    return pos


def guardar_posiciones(red: RedSocial, carpeta: str) -> None:
    pd.DataFrame([(u, x, y) for u, (x, y) in red.posiciones.items()], columns=["id_usuario", "x", "y"]) \
        .to_csv(os.path.join(carpeta, "posiciones.csv"), index=False)


# ---------------------------------------------------------------------- exportacion
def a_dataframes(red: RedSocial) -> dict:
    """La red actual (con las ediciones) en el mismo formato de los CSV originales."""
    filas = []
    for u, at in red.usuarios.items():
        fila = dict(at)
        fila["num_amigos"] = len(red.amigos.get(u, {}))
        fila["seguidores"] = sum(1 for a in red.salida.get(u, {}).values() if a.tipo == "seguidor")
        fila["siguiendo"] = sum(1 for a in red.entrada.get(u, {}).values() if a.tipo == "seguidor")
        filas.append(fila)
    usuarios = pd.DataFrame(filas)
    amistades = pd.DataFrame(list(red.aristas_amistad()), columns=["usuario_a", "usuario_b", "interacciones_90d"])
    flujos = pd.DataFrame([(o, d, a.tipo, a.interacciones, round(a.p, 4), a.capacidad, round(a.costo, 4))
                           for o, d, a in red.arcos()],
                          columns=["origen", "destino", "tipo_vinculo", "interacciones_90d", "prob_propagacion",
                                   "capacidad_mensual", "costo_influencia"])
    cascadas = pd.DataFrame([(i, c["semilla"], c["tema"], c["veracidad"], *a) for i, c in red.cascadas.items()
                             for a in c["aristas"]],
                            columns=["id_cascada", "id_semilla", "tema", "veracidad", "origen", "destino",
                                     "minuto_origen", "minuto_destino", "tipo_arista"])
    comunidades = pd.DataFrame(list(red.comunidades.values()))
    return {"usuarios.csv": usuarios, "amistades.csv": amistades, "flujos_informacion.csv": flujos,
            "cascadas.csv": cascadas, "comunidades.csv": comunidades}


def exportar_zip(red: RedSocial) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, df in a_dataframes(red).items():
            z.writestr(nombre, df.to_csv(index=False).encode("utf-8-sig"))
    return buf.getvalue()
