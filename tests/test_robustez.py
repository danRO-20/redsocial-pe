"""El aplicativo no debe fallar al agregar o quitar nodos y aristas: cada modulo se recalcula sobre la red
editada y devuelve un resultado o un mensaje claro, nunca una excepcion."""
import random

import pytest

from redsocial import servicios, validacion
from redsocial.red import ErrorRed, RedSocial


def ejecutar_todo(red):
    resultados = {
        "resumen": servicios.resumen(red),
        "segmentar": servicios.segmentar(red, 20, 12, True),
        "camaras": servicios.camaras_de_eco(red, 5, 5),
        "campania": servicios.campania(red, 3000, 5, (), ("creador", "pagina"), 50),
        "alcance": servicios.alcance(red, sorted(red.usuarios)[:2] or ["X"], 3, 0.01, 50),
        "puentes": servicios.puentes(red, "region", "Lima", "Trujillo"),
        "rumor": servicios.rumor(red, id_cascada=next(iter(red.cascadas), None)),
        "rumor_sim": servicios.rumor(red, semilla_simulada=sorted(red.usuarios)[0] if red.usuarios else "X"),
    }
    for nombre, r in resultados.items():
        assert r.ok or r.error, nombre                           # o resultado, o mensaje claro
        assert "Error inesperado" not in (r.error or ""), (nombre, r.error, r.datos.get("traza"))
    return resultados


def consistente(red):
    return all(v == 0 for _, _, v in red.verificar())


def test_ediciones_aleatorias_mantienen_consistencia_y_modulos(red):
    rnd = random.Random(2026)
    for paso in range(60):
        accion = rnd.choice(["agregar_usuario", "eliminar_usuario", "agregar_amistad", "eliminar_amistad",
                             "agregar_arco", "eliminar_arco"])
        usuarios = sorted(red.usuarios)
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
        except ErrorRed:
            pass                                                # operacion invalida: la red no cambia
        assert consistente(red), (paso, accion, red.verificar())
    ejecutar_todo(red)
    assert all(f["coincide"] for f in validacion.verificar_contra_networkx(red))


def test_eliminar_a_los_mas_influyentes(red):
    for u in sorted(red.usuarios, key=lambda u: -red.grado_salida(u))[:30]:
        red.eliminar_usuario(u)
    assert consistente(red)
    r = ejecutar_todo(red)
    assert r["campania"].ok


def test_eliminar_una_comunidad_completa(red):
    for u in [u for u in red.usuarios if red.comunidad(u) == "C08"]:
        red.eliminar_usuario(u)
    r = servicios.puentes(red, "comunidad", "C08", "C17")
    assert not r.ok and "no tiene usuarios" in r.error
    ejecutar_todo(red)


def test_quitar_casi_todos_los_usuarios(red):
    for u in sorted(red.usuarios)[3:]:
        red.eliminar_usuario(u)
    ejecutar_todo(red)
    for u in sorted(red.usuarios):
        red.eliminar_usuario(u)
    r = servicios.resumen(red)
    assert not r.ok and "no tiene usuarios" in r.error
    ejecutar_todo(red)


def test_red_vacia_y_red_minima():
    red = RedSocial()
    ejecutar_todo(red)
    a = red.agregar_usuario()
    b = red.agregar_usuario(region="Arequipa")
    red.agregar_amistad(a, b, 2, 1)
    assert consistente(red)
    ejecutar_todo(red)


@pytest.mark.parametrize("operacion, mensaje", [
    (lambda r: r.agregar_amistad("U0001", "U0001"), "sí mismo"),
    (lambda r: r.agregar_amistad("U0001", "NOEXISTE"), "no existe"),
    (lambda r: r.agregar_arco("U0001", "U0002", 0), "entre 1 y 500"),
    (lambda r: r.eliminar_amistad("U0001", "U0002"), "no son amigos"),
    (lambda r: r.agregar_usuario(region="Cusco"), "Región inválida"),
    (lambda r: r.agregar_usuario(id_usuario="U0001"), "Ya existe"),
    (lambda r: r.eliminar_usuario("X999"), "no existe"),
])
def test_operaciones_invalidas_no_alteran_la_red(red, operacion, mensaje):
    antes = (red.n_usuarios, red.n_amistades, red.n_arcos, red.version)
    with pytest.raises(ErrorRed, match=mensaje):
        operacion(red)
    assert (red.n_usuarios, red.n_amistades, red.n_arcos, red.version) == antes


def test_parametros_invalidos_devuelven_mensaje(red):
    assert not servicios.campania(red, presupuesto=0).ok
    assert not servicios.campania(red, presupuesto=5).ok                # no alcanza para ninguna cuenta
    assert not servicios.campania(red, k=0).ok
    assert not servicios.alcance(red, []).ok
    assert not servicios.alcance(red, ["NOEXISTE"]).ok
    assert not servicios.puentes(red, "region", "Lima", "Lima").ok
    assert not servicios.camaras_de_eco(red, umbral=0).ok
    assert not servicios.rumor(red, id_cascada=99999).ok


def test_los_resultados_cambian_tras_editar(red):
    antes = servicios.campania(red, 3000, 5, (), ("creador", "pagina"), 50).datos["solucion"]["semillas"]
    for u in antes:
        red.eliminar_usuario(u)
    despues = servicios.campania(red, 3000, 5, (), ("creador", "pagina"), 50).datos["solucion"]["semillas"]
    assert not set(antes) & set(despues)


def test_agregar_amistad_entre_seguidores_convierte_el_arco(red):
    o, d = next((o, d) for o, d, a in red.arcos() if a.tipo == "seguidor"
                and red.usuarios[o]["tipo_cuenta"] != "pagina" and red.usuarios[d]["tipo_cuenta"] != "pagina")
    red.agregar_amistad(o, d, 4, 2)
    assert red.salida[o][d].tipo == "amistad" and red.amigos[o][d] == 6 and consistente(red)
