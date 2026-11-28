"""Experimentos del Trabajo Final: correccion, calidad, robustez ante ediciones y escalabilidad.

Ejecucion (desde la raiz del proyecto):   python scripts/experimentos.py
Salida: resultados/resultados_tb2.md, resultados/resultados_tb2.json y resultados/escalabilidad.png
"""
import json
import os
import random
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from redsocial import datos, servicios, validacion  # noqa: E402
from redsocial.red import ErrorRed  # noqa: E402

SALIDA = os.path.join(RAIZ, "resultados")


def robustez(red, pasos=300, semilla=2026):
    """Ediciones aleatorias (agregar/quitar usuarios, amistades y arcos) y ejecucion de M1-M6 tras cada bloque."""
    rnd = random.Random(semilla)
    conteo = {"aplicadas": 0, "rechazadas": 0, "ejecuciones_modulos": 0, "fallos": 0, "violaciones": 0}
    for paso in range(pasos):
        usuarios = sorted(red.usuarios)
        accion = rnd.choice(["agregar_usuario", "eliminar_usuario", "agregar_amistad", "eliminar_amistad",
                             "agregar_arco", "eliminar_arco"])
        try:
            if accion == "agregar_usuario":
                u = red.agregar_usuario(region=rnd.choice(["Lima", "Arequipa", "Trujillo"]))
                for v in rnd.sample(usuarios, 3):
                    try:
                        red.agregar_amistad(u, v, rnd.randint(0, 5), rnd.randint(0, 5))
                    except ErrorRed:
                        pass
            elif accion == "eliminar_usuario":
                red.eliminar_usuario(rnd.choice(usuarios))
            elif accion == "agregar_amistad":
                red.agregar_amistad(rnd.choice(usuarios), rnd.choice(usuarios), rnd.randint(0, 9), rnd.randint(0, 9))
            elif accion == "eliminar_amistad":
                a = rnd.choice([u for u in usuarios if red.amigos[u]])
                red.eliminar_amistad(a, rnd.choice(sorted(red.amigos[a])))
            elif accion == "agregar_arco":
                red.agregar_arco(rnd.choice(usuarios), rnd.choice(usuarios), rnd.randint(1, 9))
            else:
                o = rnd.choice([u for u in usuarios if red.salida[u]])
                red.eliminar_arco(o, rnd.choice(sorted(red.salida[o])))
            conteo["aplicadas"] += 1
        except ErrorRed:
            conteo["rechazadas"] += 1
        conteo["violaciones"] += sum(v for _, _, v in red.verificar())
        if paso % 50 == 49:
            for r in (servicios.resumen(red), servicios.segmentar(red, 20, 12, False), servicios.camaras_de_eco(red),
                      servicios.campania(red, 3000, 5, (), ("creador", "pagina"), 50),
                      servicios.alcance(red, sorted(red.usuarios)[:1], 3), servicios.puentes(red, "region", "Lima", "Trujillo"),
                      servicios.rumor(red, id_cascada=2)):
                conteo["ejecuciones_modulos"] += 1
                conteo["fallos"] += int(not r.ok and "inesperado" in (r.error or ""))
    conteo["usuarios_finales"] = red.n_usuarios
    conteo["verificacion_networkx"] = all(f["coincide"] for f in validacion.verificar_contra_networkx(red))
    return conteo


def main():
    os.makedirs(SALIDA, exist_ok=True)
    red = datos.cargar()
    res = {}
    t = time.perf_counter()
    res["verificacion"] = validacion.verificar_contra_networkx(red)
    res["calidad_voraz"] = validacion.calidad_voraz(red)
    m = {
        "M1": servicios.segmentar(red, 20, 12, True),
        "M2": servicios.camaras_de_eco(red, 5, 5),
        "M3": servicios.campania(red, 3000, 5, (), ("creador", "pagina"), 200, True),
        "M4": servicios.alcance(red, ["U0524"], 3, 0.01, 200),
        "M5": servicios.puentes(red, "comunidad", "C08", "C17"),
        "M6": servicios.rumor(red, id_cascada=2),
    }
    res["modulos"] = {k: {"tiempo_s": round(r.tiempo, 3), "tecnica": r.tecnica, "interpretacion": r.interpretacion}
                      for k, r in m.items()}
    d3 = m["M3"].datos
    res["M3_detalle"] = {"voraz": {k: d3["solucion"][k] for k in ("semillas", "alcance", "gasto", "evaluaciones")},
                         "grado": {k: d3["grado"][k] for k in ("semillas", "alcance", "gasto")},
                         "mochila": {k: d3["mochila"][k] for k in ("semillas", "valor_estimado", "alcance", "gasto")},
                         "razon_optimo": d3.get("razon_optimo")}
    res["M1_detalle"] = {k: m["M1"].datos[k] for k in ("modularidad", "modularidad_real", "nmi", "nmi_ufds", "t_dyv", "t_ufds")}
    res["M1_detalle"]["segmentos"] = len(m["M1"].datos["segmentos"])
    res["robustez"] = robustez(red.copiar())
    res["escalabilidad"] = validacion.escalabilidad(red, tamanos=(250, 500, 1000, 1500, 2100), R=100)
    res["tiempo_total_s"] = round(time.perf_counter() - t, 1)

    with open(os.path.join(SALIDA, "resultados_tb2.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2, default=str)

    # figura de escalabilidad
    esc = res["escalabilidad"]
    tecnicas = [k for k in esc[0] if k not in ("usuarios", "amistades", "arcos")]
    fig, ax = plt.subplots(figsize=(6.4, 3.0), dpi=200)
    colores = ["#2a78d6", "#eb6834", "#1baf7a", "#9b59b6", "#e6b800", "#d6336c", "#495057"]
    for i, t_ in enumerate(tecnicas):
        ax.plot([e["usuarios"] for e in esc], [e[t_] for e in esc], marker="o", ms=3, lw=1.4,
                color=colores[i % len(colores)], label=t_)
    ax.set_yscale("log")
    ax.set_xlabel("Usuarios de la subred (V)", fontsize=8)
    ax.set_ylabel("Tiempo (s, escala log)", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(True, which="both", color="#ecebe6", lw=0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(fontsize=6.5, ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.22))
    fig.tight_layout()
    fig.savefig(os.path.join(SALIDA, "escalabilidad.png"))

    # resumen legible
    lineas = ["# Resultados del Trabajo Final (TB2)", "", "## Corrección frente a NetworkX", "",
              "| Prueba | Propio | NetworkX | Coincide | Tiempo (s) |", "|---|---|---|---|---|"]
    lineas += [f"| {f['prueba']} | {f['propio']} | {f['networkx']} | {'sí' if f['coincide'] else 'NO'} | {f['tiempo_s']} |"
               for f in res["verificacion"]]
    c = res["calidad_voraz"]
    lineas += ["", "## Calidad del voraz", "",
               f"Voraz / óptimo = {100 * c['razon']:.1f} % ({c['eval_voraz']} evaluaciones frente a {c['eval_fb']}; "
               f"{c['t_voraz']:.2f} s frente a {c['t_fb']:.2f} s).", "", "## Módulos", ""]
    for k, v in res["modulos"].items():
        lineas.append(f"**{k}** ({v['tecnica']}; {v['tiempo_s']} s)")
        lineas += [f"- {x}" for x in v["interpretacion"]]
        lineas.append("")
    r = res["robustez"]
    lineas += ["## Robustez ante ediciones", "",
               f"{r['aplicadas']} ediciones aplicadas y {r['rechazadas']} rechazadas con mensaje; "
               f"{r['ejecuciones_modulos']} ejecuciones de módulos, {r['fallos']} fallos; "
               f"{r['violaciones']} violaciones de consistencia; verificación con NetworkX al final: "
               f"{'coincide' if r['verificacion_networkx'] else 'NO coincide'}.", "", "## Escalabilidad", "",
               "| V | E_A | E_F | " + " | ".join(tecnicas) + " |", "|" + "---|" * (3 + len(tecnicas))]
    for e in esc:
        lineas.append(f"| {e['usuarios']} | {e['amistades']} | {e['arcos']} | " +
                      " | ".join(f"{e[t_]:.4f}" for t_ in tecnicas) + " |")
    with open(os.path.join(SALIDA, "resultados_tb2.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    print("\n".join(lineas))


if __name__ == "__main__":
    main()
