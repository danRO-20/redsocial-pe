"""Editor de la red: agregar o quitar usuarios, amistades y arcos. Tras cada cambio, todos los modulos se
recalculan automaticamente sobre la red nueva (la cache de resultados depende de la version de la red)."""
import random

import pandas as pd
import streamlit as st

from redsocial import datos, servicios
from redsocial.red import REGIONES, TIPOS_CUENTA
from vistas import estado

estado.encabezado("ED", "Panel general", "Editor de la red",
    "Agregue o elimine usuarios, amistades y conexiones. Las operaciones inválidas se rechazan con un mensaje y "
    "<b>la red no se altera</b>; tras cada cambio, los módulos M1–M6 se recalculan automáticamente con la red editada.",
    ["Altas y bajas", "Cambios masivos", "Verificación de consistencia", "Recálculo automático"])
estado.mostrar_aviso()
red = estado.red()
temas = sorted({at.get("tema_interes") for at in red.usuarios.values() if at.get("tema_interes")}) or ["Noticias locales"]
comunidades = sorted(red.comunidades)

pest = st.tabs([":material/person: Usuarios", ":material/handshake: Amistades", ":material/arrow_right_alt: Arcos de flujo", ":material/bolt: Pruebas rápidas", ":material/database: Dataset", ":material/fact_check: Historial y consistencia"],
               key="editor_pestania", on_change="rerun")  # recuerda la pestania tras cada edicion

# --------------------------------------------------------------------------- usuarios
with pest[0]:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Agregar usuario")
        with st.form("form_agregar_usuario", clear_on_submit=True):
            a1, a2 = st.columns(2)
            region = a1.selectbox("Región", REGIONES)
            tipo = a2.selectbox("Tipo de cuenta", TIPOS_CUENTA)
            tema = a1.selectbox("Tema de interés", temas)
            comunidad = a2.selectbox("Comunidad", ["NUEVO"] + comunidades,
                                     help="NUEVO: usuario sin comunidad de referencia (no se usa para validar).")
            edad = a1.number_input("Edad", 13, 100, 25)
            tarifa = a2.number_input("Tarifa de campaña (S/)", 0, 5000, 0, step=10,
                                     help="0 = automática según el tipo (persona S/ 10, creador S/ 300, página S/ 400).")
            amigos = st.multiselect("Amigos iniciales (opcional)", estado.opciones_usuarios(
                lambda at: at["tipo_cuenta"] != "pagina"), format_func=estado.describir, max_selections=50,
                                    placeholder="Busque por id (opcional)…")
            inter = st.slider("Interacciones en cada sentido con cada amigo", 0, 20, 3)
            if st.form_submit_button("Agregar usuario", type="primary"):
                def accion():
                    u = red.agregar_usuario(region=region, tipo_cuenta=tipo, tema_interes=tema,
                                            edad=None if tipo == "pagina" else int(edad),
                                            tarifa=int(tarifa) or None,
                                            comunidad_ref=comunidad)
                    errores = []
                    for v in amigos:
                        try:
                            red.agregar_amistad(u, v, inter, inter)
                        except Exception as e:
                            errores.append(str(e))
                    red.reubicar(u)
                    return u, errores
                if estado.editar(accion, exito=None):
                    u, errores = st.session_state.ultimo_resultado
                    st.session_state.aviso = ("ok", f"Se agregó {u} con {len(amigos) - len(errores)} amistades. "
                                                    "Los módulos ya usan la red nueva.")
                st.rerun()
    with c2:
        st.subheader("Eliminar usuario")
        with st.form("form_eliminar_usuario"):
            u = st.selectbox("Usuario", estado.opciones_usuarios(), format_func=estado.describir, index=None,
                             placeholder="Escriba el id (p. ej. U0524)…")
            st.caption("Se eliminan también sus amistades, sus arcos de flujo y sus aristas en las cascadas.")
            if st.form_submit_button("Eliminar usuario", type="primary"):
                if u is None:
                    st.session_state.aviso = ("error", "Elija un usuario para eliminar.")
                else:
                    estado.editar(red.eliminar_usuario, u)
                st.rerun()
        if red.n_usuarios:
            st.markdown("**Usuarios agregados en esta sesión**")
            nuevos = [u for u, at in red.usuarios.items() if at.get("comunidad_ref") == "NUEVO"
                      or u not in estado.red_base().usuarios]
            st.write(", ".join(nuevos) if nuevos else "Ninguno.")

# --------------------------------------------------------------------------- amistades
with pest[1]:
    personas = estado.opciones_usuarios(lambda at: at["tipo_cuenta"] != "pagina")
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Agregar amistad")
        with st.form("form_agregar_amistad"):
            a = st.selectbox("Usuario A", personas, format_func=estado.describir, index=None, key="am_a")
            b = st.selectbox("Usuario B", personas, format_func=estado.describir, index=None, key="am_b")
            i1, i2 = st.columns(2)
            ab = i1.number_input("Interacciones de B con A", 0, 500, 3)
            ba = i2.number_input("Interacciones de A con B", 0, 500, 3)
            if st.form_submit_button("Agregar amistad", type="primary"):
                if a is None or b is None:
                    st.session_state.aviso = ("error", "Elija los dos usuarios.")
                else:
                    estado.editar(red.agregar_amistad, a, b, int(ab), int(ba))
                st.rerun()
    with c2:
        st.subheader("Eliminar amistad")
        a2 = st.selectbox("Usuario", personas, format_func=estado.describir, index=None, key="del_am_a")
        amigos_de = sorted(red.amigos.get(a2, {})) if a2 else []
        with st.form("form_eliminar_amistad"):
            b2 = st.selectbox("Amigo", amigos_de, index=None, format_func=estado.describir,
                              placeholder="Primero elija el usuario" if not a2 else "Elija un amigo…")
            if st.form_submit_button("Eliminar amistad", type="primary"):
                if a2 is None or b2 is None:
                    st.session_state.aviso = ("error", "Elija el usuario y uno de sus amigos.")
                else:
                    estado.editar(red.eliminar_amistad, a2, b2)
                st.rerun()

# --------------------------------------------------------------------------- arcos
with pest[2]:
    todos = estado.opciones_usuarios()
    st.caption("Un arco **origen → destino** significa que el destino interactúa con las publicaciones del origen "
               "(lo sigue). Si ya son amigos, el arco refuerza la amistad.")
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Agregar arco")
        with st.form("form_agregar_arco"):
            o = st.selectbox("Origen (autor del contenido)", todos, format_func=estado.describir, index=None)
            d = st.selectbox("Destino (quien lo recibe)", todos, format_func=estado.describir, index=None)
            n = st.number_input("Interacciones en 90 días", 1, 500, 5)
            if st.form_submit_button("Agregar arco", type="primary"):
                if o is None or d is None:
                    st.session_state.aviso = ("error", "Elija el origen y el destino.")
                else:
                    estado.editar(red.agregar_arco, o, d, int(n))
                st.rerun()
    with c2:
        st.subheader("Eliminar arco")
        o2 = st.selectbox("Origen", todos, format_func=estado.describir, index=None, key="del_arco_o")
        destinos = sorted(red.salida.get(o2, {})) if o2 else []
        with st.form("form_eliminar_arco"):
            d2 = st.selectbox("Destino", destinos, index=None, format_func=estado.describir)
            if st.form_submit_button("Eliminar arco", type="primary"):
                if o2 is None or d2 is None:
                    st.session_state.aviso = ("error", "Elija el origen y uno de sus destinos.")
                else:
                    estado.editar(red.eliminar_arco, o2, d2)
                st.rerun()

# --------------------------------------------------------------------------- pruebas rapidas
with pest[3]:
    st.markdown("Cambios masivos para comprobar que el aplicativo se adapta sin fallar.")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.subheader("Eliminar al azar")
        n = st.number_input("Usuarios a eliminar", 1, 2000, 50, key="n_azar")
        if st.button("Eliminar usuarios al azar"):
            def accion():
                elegidos = random.Random(red.version).sample(sorted(red.usuarios), min(int(n), red.n_usuarios))
                for u in elegidos:
                    red.eliminar_usuario(u)
                return elegidos
            estado.editar(accion, exito=f"Se eliminaron {min(int(n), red.n_usuarios)} usuarios al azar.")
            st.rerun()
    with c2:
        st.subheader("Quitar a los más influyentes")
        n2 = st.number_input("Cuentas con más seguidores a quitar", 1, 100, 5, key="n_top")
        if st.button("Eliminar los más influyentes"):
            def accion():
                top = sorted(red.usuarios, key=lambda u: (-red.grado_salida(u), u))[:int(n2)]
                for u in top:
                    red.eliminar_usuario(u)
                return top
            estado.editar(accion, exito=f"Se eliminaron las {int(n2)} cuentas con más alcance directo.")
            st.rerun()
    with c3:
        st.subheader("Agregar usuarios al azar")
        n3 = st.number_input("Usuarios a agregar", 1, 500, 20, key="n_add")
        if st.button("Agregar usuarios al azar"):
            def accion():
                rnd = random.Random(1000 + red.version)
                base = [u for u, at in red.usuarios.items() if at["tipo_cuenta"] != "pagina"]
                nuevos = []
                for _ in range(int(n3)):
                    u = red.agregar_usuario(region=rnd.choice(REGIONES), tema_interes=rnd.choice(temas),
                                            edad=rnd.randint(16, 70))
                    for v in rnd.sample(base, min(len(base), rnd.randint(1, 8))):
                        red.agregar_amistad(u, v, rnd.randint(0, 6), rnd.randint(0, 6))
                    red.reubicar(u)
                    base.append(u)
                    nuevos.append(u)
                return nuevos
            estado.editar(accion, exito=f"Se agregaron {int(n3)} usuarios con amistades aleatorias.")
            st.rerun()
    st.divider()
    if st.button("Restaurar el dataset original", type="secondary", icon=":material/restart_alt:"):
        estado.reemplazar_red(estado.red_base().copiar(), "Se restauró el dataset original.")
        st.session_state.red.historial = []
        st.session_state.aviso = ("ok", "Se restauró el dataset original RedSocial-PE.")
        st.rerun()

# --------------------------------------------------------------------------- dataset
with pest[4]:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Descargar la red actual")
        st.caption("Los cinco CSV con las ediciones aplicadas, en el mismo formato del dataset original.")
        st.download_button("Descargar CSV (zip)", data=datos.exportar_zip(red), file_name="redsocial_editada.zip",
                           mime="application/zip")
    with c2:
        st.subheader("Cargar otro dataset")
        st.caption("Suba los cinco CSV (usuarios, amistades, flujos_informacion, cascadas, comunidades). "
                   "Las filas inválidas se descartan.")
        archivos = st.file_uploader("Archivos CSV", type="csv", accept_multiple_files=True)
        if archivos and st.button("Usar estos archivos"):
            try:
                nueva = datos.cargar({f.name: f.getvalue() for f in archivos})
                if nueva.n_usuarios == 0:
                    raise ValueError("usuarios.csv no tiene filas.")
                estado.reemplazar_red(nueva, f"Se cargó un dataset propio ({nueva.n_usuarios} usuarios).")
                st.session_state.aviso = ("ok", f"Dataset cargado: {nueva.n_usuarios} usuarios.")
            except Exception as e:
                st.session_state.aviso = ("error", f"No se pudo cargar el dataset: {e}")
            st.rerun()

# --------------------------------------------------------------------------- historial
with pest[5]:
    c1, c2 = st.columns([1, 1])
    with c1:
        st.subheader("Historial de cambios")
        if red.historial:
            st.dataframe(pd.DataFrame([(c.version, c.descripcion) for c in reversed(red.historial)],
                                      columns=["versión", "cambio"]), hide_index=True, width="stretch", height=320)
        else:
            st.write("Sin cambios: se está usando el dataset original.")
    with c2:
        st.subheader("Consistencia entre capas")
        reglas = red.verificar()
        df = pd.DataFrame(reglas, columns=["regla", "revisados", "violaciones"])
        st.dataframe(df, hide_index=True, width="stretch")
        if df.violaciones.sum() == 0:
            st.success("Todas las reglas se cumplen con la red actual.")
        else:
            st.warning("Hay violaciones: revise los datos cargados.")

# --------------------------------------------------------------------------- impacto automatico
st.divider()
estado.seccion("Impacto en la red actual (recalculado automáticamente)")
res = estado.calcular(("resumen",), servicios.resumen)
if res.ok:
    seg = estado.calcular(("segmentar", 20, 12, False), servicios.segmentar, 20, 12, False)
    cam = estado.calcular(("camaras", 5, 5), servicios.camaras_de_eco, 5, 5)
    base = estado.red_base()
    c = st.columns(6)
    c[0].metric("Usuarios", estado.num(res.datos["usuarios"]), res.datos["usuarios"] - base.n_usuarios or None)
    c[1].metric("Amistades", estado.num(res.datos["amistades"]), res.datos["amistades"] - base.n_amistades or None)
    c[2].metric("Arcos de flujo", estado.num(res.datos["arcos"]), res.datos["arcos"] - base.n_arcos or None)
    c[3].metric("Componentes", res.datos["componentes"])
    c[4].metric("Segmentos (M1)", len(seg.datos.get("segmentos", [])) if seg.ok else "—")
    c[5].metric("Cámaras (M2)", len(cam.datos.get("camaras", [])) if cam.ok else "—")
    st.caption(f"Recalculado en {res.tiempo + seg.tiempo + cam.tiempo:.2f} s sobre la versión {red.version} de la red.")
else:
    st.error(res.error)
