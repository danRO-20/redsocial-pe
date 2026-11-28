"""Prueba de la interfaz con el probador oficial de Streamlit: cada pagina carga sin excepciones, tambien
despues de editar la red desde el Editor (agregar y eliminar usuarios)."""
import os

import pytest
from streamlit.testing.v1 import AppTest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGINAS = ["vistas/inicio.py", "vistas/editor.py", "vistas/m1_segmentos.py", "vistas/m2_camaras.py",
           "vistas/m3_campania.py", "vistas/m4_alcance.py", "vistas/m5_puentes.py", "vistas/m6_rumores.py",
           "vistas/validacion.py"]


@pytest.fixture(scope="module")
def app():
    at = AppTest.from_file(os.path.join(RAIZ, "app.py"), default_timeout=300)
    at.run()
    assert not at.exception
    return at


def recorrer(at):
    for p in PAGINAS:
        at.switch_page(p)
        at.run()
        assert not at.exception, (p, [e.value for e in at.exception])


def test_paginas_cargan(app):
    recorrer(app)


def test_paginas_tras_editar_la_red(app):
    red = app.session_state["red"]
    nuevo = red.agregar_usuario(region="Arequipa")
    red.agregar_amistad(nuevo, "U0002", 3, 3)
    for u in ["U0524", "U0452", "U0853"]:                 # cuentas usadas como valores por defecto
        red.eliminar_usuario(u)
    for u in [u for u in list(red.usuarios) if red.comunidad(u) == "C08"]:
        red.eliminar_usuario(u)                           # comunidad por defecto de M5
    recorrer(app)
    assert app.session_state["red"].version > 0


def boton(at, etiqueta):
    return next(b for b in at.button if b.label == etiqueta)


def test_editor_desde_la_interfaz(app):
    app.switch_page("vistas/editor.py")
    app.run()
    red = app.session_state["red"]
    antes = red.version
    boton(app, "Eliminar usuario").click()            # sin elegir usuario: debe avisar y no tocar la red
    app.run()
    assert not app.exception and app.session_state["red"].version == antes
    assert any("Elija un usuario" in e.value for e in app.error)
    n = app.session_state["red"].n_usuarios
    boton(app, "Agregar usuarios al azar").click()
    app.run()
    assert not app.exception and app.session_state["red"].n_usuarios == n + 20
    boton(app, "Eliminar los más influyentes").click()
    app.run()
    assert not app.exception and app.session_state["red"].n_usuarios == n + 15
    recorrer(app)                                     # todos los modulos funcionan con la red editada
