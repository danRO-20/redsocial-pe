"""Estado de la sesion: red editable, cache de resultados por version y acciones de edicion seguras."""
from __future__ import annotations

import html
import os

import streamlit as st

from redsocial import datos
from redsocial.red import ErrorRed, RedSocial


@st.cache_resource(show_spinner="Cargando RedSocial-PE…")
def red_base() -> RedSocial:
    """El dataset original se lee una sola vez por proceso; cada sesion trabaja sobre su propia copia."""
    return datos.cargar()


def red() -> RedSocial:
    if "red" not in st.session_state:
        st.session_state.red = red_base().copiar()
        st.session_state.memo = {}
    return st.session_state.red


def reemplazar_red(nueva: RedSocial, descripcion: str) -> None:
    anterior = st.session_state.get("red")
    nueva.version = (anterior.version if anterior else 0) + 1
    nueva.historial = list(anterior.historial if anterior else []) + []
    from redsocial.red import Cambio
    nueva.historial.append(Cambio(nueva.version, descripcion))
    st.session_state.red = nueva
    st.session_state.memo = {}


def calcular(clave: tuple, funcion, *args, **kwargs):
    """Ejecuta `funcion` solo si cambiaron los parametros o la red (la clave incluye la version)."""
    r = red()
    memo = st.session_state.setdefault("memo", {})
    k = (clave, r.version)
    if k not in memo:
        if len(memo) > 40:
            memo.clear()
        memo[k] = funcion(r, *args, **kwargs)
    return memo[k]


def editar(accion, *args, exito: str | None = None, **kwargs) -> bool:
    """Aplica una edicion; si es invalida muestra el motivo sin alterar la red."""
    r = red()
    try:
        salida = accion(*args, **kwargs)
    except ErrorRed as e:
        st.session_state.aviso = ("error", str(e))
        return False
    except Exception as e:                            # nunca dejar caer la aplicacion
        st.session_state.aviso = ("error", f"No se pudo aplicar el cambio: {e}")
        return False
    st.session_state.aviso = ("ok", exito or r.historial[-1].descripcion)
    st.session_state.ultimo_resultado = salida
    return True


def mostrar_aviso() -> None:
    """Resultado de la ultima edicion. El contenedor existe siempre para que los elementos posteriores
    (por ejemplo, las pestanias del editor) conserven su posicion y no vuelvan a la primera pestania."""
    caja = st.container()
    aviso = st.session_state.pop("aviso", None)
    if aviso:
        if aviso[0] == "ok":
            caja.success(aviso[1], icon=":material/check_circle:")
            st.toast(aviso[1], icon=":material/check_circle:")
        else:
            caja.error(aviso[1], icon=":material/error:")
            st.toast("Cambio rechazado: la red no se modificó.", icon=":material/block:")


def mostrar_resultado(r, mostrar_tiempo: bool = True) -> bool:
    """Cabecera comun: error, tecnica, complejidad, tiempo e interpretacion. Devuelve r.ok."""
    if not r.ok:
        st.error(r.error, icon=":material/error:")
        return False
    if mostrar_tiempo:
        st.markdown(f'<div class="rs-ficha"><span><b>Técnica</b> · {html.escape(r.tecnica)}</span>'
                    f'<span><b>Complejidad</b> · {html.escape(r.complejidad)}</span>'
                    f'<span><b>Tiempo</b> · {r.tiempo:.3f} s</span></div>', unsafe_allow_html=True)
    if r.interpretacion:
        cuerpo = "\n\n".join(f"• {t}" for t in r.interpretacion)
        st.info(f"**Lectura para el equipo de comunicación**\n\n{cuerpo}", icon=":material/insights:")
    for a in r.advertencias:
        st.warning(a, icon=":material/warning:")
    return True


def etiqueta_version() -> None:
    r = red()
    cambios = len(r.historial)
    if cambios:
        st.caption(f"Resultados recalculados sobre la red editada · versión {r.version} · {cambios} cambio(s) "
                   f"respecto del dataset original · {num(r.n_usuarios)} usuarios.")
    else:
        st.caption(f"Dataset original RedSocial-PE · {num(r.n_usuarios)} usuarios.")


# ---------------------------------------------------------------------- identidad visual
_CSS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "estilo.css")


def aplicar_estilo() -> None:
    with open(_CSS, encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


def marca_lateral() -> None:
    """Logo del sistema sobre el menu lateral (emblema generico: cruz de salud + red)."""
    recursos = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recursos")
    st.logo(os.path.join(recursos, "logo.png"), size="large", icon_image=os.path.join(recursos, "emblema.png"))


def encabezado(icono: str, kicker: str, titulo: str, texto: str, chips=()) -> None:
    """Banda superior de cada pagina: que decision apoya y con que tecnicas."""
    chips_html = "".join(f"<span>{html.escape(c)}</span>" for c in chips)
    # `kicker` se conserva en la firma por compatibilidad; el titulo ya identifica la pagina
    st.markdown(f'<div class="rs-hero" title="{html.escape(kicker)}"><div class="icono">{icono}</div><div>'
                f'<div class="titulo">{html.escape(titulo)}</div>'
                f'<div class="texto">{texto}</div><div class="chips">{chips_html}</div></div></div>',
                unsafe_allow_html=True)


def panel(titulo: str = "Parámetros del análisis"):
    """Tarjeta con borde para los controles de un modulo; devuelve el contenedor."""
    caja = st.container(border=True)
    caja.markdown(f'<div class="rs-panel-titulo">{html.escape(titulo)}</div>', unsafe_allow_html=True)
    return caja


def seccion(texto: str) -> None:
    st.markdown(f'<div class="rs-seccion">{html.escape(texto)}</div>', unsafe_allow_html=True)


def num(x) -> str:
    """Numero con espacio fino como separador de miles."""
    return f"{x:,}".replace(",", " ")


def opciones_usuarios(filtro=None) -> list:
    r = red()
    return sorted(u for u, at in r.usuarios.items() if filtro is None or filtro(at))


def describir(u: str) -> str:
    at = red().usuarios.get(u)
    if not at:
        return u
    return f"{u} · {at['tipo_cuenta']} · {at['region']} · {at.get('tema_interes', '')}"
