"""Modelo de la red social RedSocial-PE como grafo de dos capas, editable en tiempo de ejecucion.

Capa de amistad  G_A = (V, E_A): no dirigida; peso = interacciones en 90 dias (fuerza del lazo).
Capa de flujo    G_F = (V, E_F): dirigida; el arco u -> v existe si v interactuo con publicaciones de u.
                 Cada arco guarda sus interacciones n y de ellas se derivan:
                   p         = min(P_MAX, 1 - (1 - P0)^n)   probabilidad de propagacion
                   capacidad = ceil(n / 3)                  publicaciones al mes que transmite
                   costo     = -ln p                        para buscar la cadena de influencia mas probable

Toda modificacion (agregar o quitar usuarios, amistades o arcos) mantiene las reglas de consistencia
entre capas e incrementa `version`, de modo que los modulos del aplicativo recalculan sus resultados
de forma automatica. Las operaciones invalidas no rompen la red: lanzan ErrorRed con un mensaje claro.
"""
from __future__ import annotations

import copy
import math
import re
from dataclasses import dataclass, field

P0 = 0.00716          # probabilidad base por interaccion (calibrada en el TB1: contagio medio 0.35)
P_MAX = 0.5           # tope de la probabilidad de propagacion por arco
TIPOS_CUENTA = ("persona", "creador", "pagina")
REGIONES = ("Lima", "Arequipa", "Trujillo")
SIN_COMUNIDAD = "SIN_COMUNIDAD"


class ErrorRed(ValueError):
    """Operacion invalida sobre la red (usuario inexistente, arco repetido, etc.)."""


@dataclass(slots=True)
class Arco:
    interacciones: int
    tipo: str                     # "amistad" o "seguidor"

    @property
    def p(self) -> float:
        return probabilidad(self.interacciones)

    @property
    def capacidad(self) -> int:
        return capacidad(self.interacciones)

    @property
    def costo(self) -> float:
        return -math.log(self.p)


def probabilidad(n: int) -> float:
    return min(P_MAX, 1.0 - (1.0 - P0) ** max(1, int(n)))


def capacidad(n: int) -> int:
    return max(1, math.ceil(int(n) / 3))


@dataclass
class Cambio:
    version: int
    descripcion: str


@dataclass
class RedSocial:
    usuarios: dict = field(default_factory=dict)          # id -> atributos
    amigos: dict = field(default_factory=dict)            # id -> {vecino: interacciones}
    salida: dict = field(default_factory=dict)            # origen -> {destino: Arco}
    entrada: dict = field(default_factory=dict)           # destino -> {origen: Arco}
    comunidades: dict = field(default_factory=dict)       # id_comunidad -> atributos
    cascadas: dict = field(default_factory=dict)          # id_cascada -> {semilla, tema, veracidad, aristas}
    posiciones: dict = field(default_factory=dict)        # id -> (x, y) para dibujar
    version: int = 0
    historial: list = field(default_factory=list)

    # ------------------------------------------------------------------ consultas basicas
    @property
    def nodos(self) -> list:
        return list(self.usuarios)

    @property
    def n_usuarios(self) -> int:
        return len(self.usuarios)

    @property
    def n_amistades(self) -> int:
        return sum(len(v) for v in self.amigos.values()) // 2

    @property
    def n_arcos(self) -> int:
        return sum(len(v) for v in self.salida.values())

    def existe(self, u: str) -> bool:
        return u in self.usuarios

    def exigir(self, *ids: str) -> None:
        for u in ids:
            if u not in self.usuarios:
                raise ErrorRed(f"El usuario {u!r} no existe en la red.")

    def comunidad(self, u: str) -> str:
        return self.usuarios[u].get("comunidad_ref", SIN_COMUNIDAD)

    def region(self, u: str) -> str:
        return self.usuarios[u].get("region", "")

    def tarifa(self, u: str) -> int:
        return int(self.usuarios[u].get("tarifa_campania_soles", 10) or 10)

    def grado_salida(self, u: str) -> int:
        return len(self.salida.get(u, {}))

    def aristas_amistad(self):
        """(a, b, interacciones) con a < b, en orden determinista."""
        for a in sorted(self.amigos):
            for b, w in self.amigos[a].items():
                if a < b:
                    yield a, b, w

    def arcos(self, umbral: int = 0):
        """(origen, destino, Arco) con interacciones >= umbral."""
        for o, vecinos in self.salida.items():
            for d, arco in vecinos.items():
                if arco.interacciones >= umbral:
                    yield o, d, arco

    def ady_amistad(self) -> dict:
        return {u: self.amigos.get(u, {}) for u in self.usuarios}

    def ady_flujo_prob(self) -> dict:
        """origen -> [(destino, p)] (para simular la Cascada Independiente)."""
        return {u: [(d, a.p) for d, a in self.salida.get(u, {}).items()] for u in self.usuarios}

    def densidad(self) -> float:
        n = self.n_usuarios
        return 2 * self.n_amistades / (n * (n - 1)) if n > 1 else 0.0

    def particion_real(self) -> list:
        grupos: dict = {}
        for u, at in self.usuarios.items():
            c = at.get("comunidad_ref", SIN_COMUNIDAD)
            if c not in (SIN_COMUNIDAD, "NUEVO", "", None):
                grupos.setdefault(c, []).append(u)
        return list(grupos.values())

    # ------------------------------------------------------------------ registro de cambios
    def _registrar(self, texto: str) -> None:
        self.version += 1
        self.historial.append(Cambio(self.version, texto))

    def copiar(self) -> "RedSocial":
        return copy.deepcopy(self)

    def subred(self, nodos) -> "RedSocial":
        """Subgrafo inducido por `nodos` en ambas capas (para los experimentos de escalabilidad)."""
        conj = set(nodos) & set(self.usuarios)
        sub = RedSocial(comunidades=copy.deepcopy(self.comunidades))
        for u in self.usuarios:
            if u in conj:
                sub.usuarios[u] = dict(self.usuarios[u])
                sub.amigos[u] = {v: w for v, w in self.amigos[u].items() if v in conj}
                sub.salida[u] = {v: Arco(a.interacciones, a.tipo) for v, a in self.salida[u].items() if v in conj}
                sub.posiciones[u] = self.posiciones.get(u, (0.0, 0.0))
        sub.entrada = {u: {} for u in sub.usuarios}
        for o, vecinos in sub.salida.items():
            for d, a in vecinos.items():
                sub.entrada[d][o] = a
        return sub

    # ------------------------------------------------------------------ edicion: usuarios
    def siguiente_id(self) -> str:
        mayor = 0
        for u in self.usuarios:
            m = re.fullmatch(r"U(\d+)", u)
            if m:
                mayor = max(mayor, int(m.group(1)))
        return f"U{mayor + 1:04d}"

    def agregar_usuario(self, region: str = "Lima", tipo_cuenta: str = "persona", tema_interes: str = "Noticias locales",
                        edad: int | None = 25, tarifa: int | None = None, comunidad_ref: str = "NUEVO",
                        id_usuario: str | None = None) -> str:
        if region not in REGIONES:
            raise ErrorRed(f"Región inválida: {region!r}. Use {', '.join(REGIONES)}.")
        if tipo_cuenta not in TIPOS_CUENTA:
            raise ErrorRed(f"Tipo de cuenta inválido: {tipo_cuenta!r}.")
        u = (id_usuario or self.siguiente_id()).strip()
        if not re.fullmatch(r"[A-Za-z0-9_\-]{1,20}", u):
            raise ErrorRed("El identificador solo puede tener letras, números, '_' o '-' (máximo 20).")
        if u in self.usuarios:
            raise ErrorRed(f"Ya existe un usuario con el id {u}.")
        if edad is not None and not (13 <= int(edad) <= 100):
            raise ErrorRed("La edad debe estar entre 13 y 100 años.")
        if tarifa is None:
            tarifa = {"persona": 10, "creador": 300, "pagina": 400}[tipo_cuenta]
        if int(tarifa) <= 0:
            raise ErrorRed("La tarifa debe ser mayor que cero.")
        self.usuarios[u] = {"id_usuario": u, "tipo_cuenta": tipo_cuenta, "region": region,
                            "comunidad_ref": comunidad_ref, "tema_interes": tema_interes,
                            "edad": None if tipo_cuenta == "pagina" else edad,
                            "tarifa_campania_soles": int(tarifa)}
        self.amigos[u] = {}
        self.salida[u] = {}
        self.entrada[u] = {}
        self.posiciones[u] = self._posicion_inicial(u)
        self._registrar(f"Se agregó el usuario {u} ({tipo_cuenta}, {region}).")
        return u

    def eliminar_usuario(self, u: str) -> None:
        self.exigir(u)
        for v in list(self.amigos.get(u, {})):
            self.amigos[v].pop(u, None)
        for d in list(self.salida.get(u, {})):
            self.entrada[d].pop(u, None)
        for o in list(self.entrada.get(u, {})):
            self.salida[o].pop(u, None)
        for estructura in (self.usuarios, self.amigos, self.salida, self.entrada, self.posiciones):
            estructura.pop(u, None)
        quitadas = 0
        for c in self.cascadas.values():           # las cascadas pierden las aristas del usuario
            antes = len(c["aristas"])
            c["aristas"] = [a for a in c["aristas"] if a[0] != u and a[1] != u]
            quitadas += antes - len(c["aristas"])
        extra = f" y {quitadas} aristas de cascadas" if quitadas else ""
        self._registrar(f"Se eliminó el usuario {u} con todas sus conexiones{extra}.")

    # ------------------------------------------------------------------ edicion: amistades
    def agregar_amistad(self, a: str, b: str, inter_ab: int = 3, inter_ba: int = 3) -> None:
        """Crea la amistad {a, b}. inter_ab = veces que b interactuo con a (arco a -> b) y viceversa."""
        self.exigir(a, b)
        if a == b:
            raise ErrorRed("Un usuario no puede ser amigo de sí mismo.")
        if b in self.amigos[a]:
            raise ErrorRed(f"{a} y {b} ya son amigos.")
        if "pagina" in (self.usuarios[a]["tipo_cuenta"], self.usuarios[b]["tipo_cuenta"]):
            raise ErrorRed("Las páginas institucionales no tienen amistades; use un arco de seguidor.")
        inter_ab, inter_ba = int(inter_ab), int(inter_ba)
        if inter_ab < 0 or inter_ba < 0 or inter_ab > 500 or inter_ba > 500:
            raise ErrorRed("Las interacciones deben estar entre 0 y 500.")
        for o, d in ((a, b), (b, a)):              # un seguidor previo pasa a ser lazo de amistad
            if d in self.salida[o]:
                self._quitar_arco(o, d)
        self.amigos[a][b] = self.amigos[b][a] = inter_ab + inter_ba
        if inter_ab > 0:
            self._poner_arco(a, b, inter_ab, "amistad")
        if inter_ba > 0:
            self._poner_arco(b, a, inter_ba, "amistad")
        self._registrar(f"Se agregó la amistad {a} - {b} ({inter_ab + inter_ba} interacciones).")

    def eliminar_amistad(self, a: str, b: str) -> None:
        self.exigir(a, b)
        if b not in self.amigos[a]:
            raise ErrorRed(f"{a} y {b} no son amigos.")
        del self.amigos[a][b], self.amigos[b][a]
        for o, d in ((a, b), (b, a)):
            if d in self.salida[o] and self.salida[o][d].tipo == "amistad":
                self._quitar_arco(o, d)
        self._registrar(f"Se eliminó la amistad {a} - {b}.")

    # ------------------------------------------------------------------ edicion: arcos de flujo
    def agregar_arco(self, origen: str, destino: str, interacciones: int = 3) -> None:
        """destino interactua con publicaciones de origen. Si son amigos, actualiza el lazo de amistad."""
        self.exigir(origen, destino)
        if origen == destino:
            raise ErrorRed("Un arco no puede unir a un usuario consigo mismo.")
        n = int(interacciones)
        if not 1 <= n <= 500:
            raise ErrorRed("Las interacciones de un arco deben estar entre 1 y 500.")
        if destino in self.salida[origen]:
            raise ErrorRed(f"Ya existe el arco {origen} -> {destino}.")
        if destino in self.amigos[origen]:
            self._poner_arco(origen, destino, n, "amistad")
            self.amigos[origen][destino] += n
            self.amigos[destino][origen] += n
        else:
            self._poner_arco(origen, destino, n, "seguidor")
        self._registrar(f"Se agregó el arco {origen} -> {destino} ({n} interacciones).")

    def eliminar_arco(self, origen: str, destino: str) -> None:
        self.exigir(origen, destino)
        if destino not in self.salida[origen]:
            raise ErrorRed(f"No existe el arco {origen} -> {destino}.")
        arco = self.salida[origen][destino]
        if arco.tipo == "amistad":                 # el peso de la amistad es la suma de sus dos arcos
            self.amigos[origen][destino] -= arco.interacciones
            self.amigos[destino][origen] -= arco.interacciones
        self._quitar_arco(origen, destino)
        self._registrar(f"Se eliminó el arco {origen} -> {destino}.")

    def _poner_arco(self, o: str, d: str, n: int, tipo: str) -> None:
        arco = Arco(int(n), tipo)
        self.salida[o][d] = arco
        self.entrada[d][o] = arco

    def _quitar_arco(self, o: str, d: str) -> None:
        self.salida[o].pop(d, None)
        self.entrada[d].pop(o, None)

    # ------------------------------------------------------------------ disposicion para dibujar
    def _posicion_inicial(self, u: str) -> tuple:
        """Un usuario nuevo se dibuja junto a su comunidad o a sus amigos (o en una zona libre)."""
        import random
        import zlib
        rnd = random.Random(zlib.crc32(u.encode()))
        com = self.usuarios[u].get("comunidad_ref")
        pts = [self.posiciones[v] for v in self.posiciones if self.usuarios.get(v, {}).get("comunidad_ref") == com] \
            if com not in ("NUEVO", SIN_COMUNIDAD) else []
        if pts:
            x = sum(p[0] for p in pts) / len(pts)
            y = sum(p[1] for p in pts) / len(pts)
            return (x + rnd.uniform(-0.12, 0.12), y + rnd.uniform(-0.12, 0.12))
        return (rnd.uniform(-3.2, -1.6), rnd.uniform(-2.4, -2.1))

    def reubicar(self, u: str) -> None:
        """Tras agregar amistades a un usuario nuevo, se lo acerca al centro de sus amigos."""
        vecinos = [self.posiciones[v] for v in self.amigos.get(u, {}) if v in self.posiciones]
        if vecinos:
            x = sum(p[0] for p in vecinos) / len(vecinos)
            y = sum(p[1] for p in vecinos) / len(vecinos)
            self.posiciones[u] = (x + 0.05, y + 0.05)

    # ------------------------------------------------------------------ consistencia entre capas
    def verificar(self) -> list:
        """Reglas de consistencia del TB1 (validar_consistencia.py) evaluadas sobre la red actual.
        Devuelve [(regla, revisados, violaciones)]."""
        reglas = []
        arcos = list(self.arcos())
        amistad = [(o, d) for o, d, a in arcos if a.tipo == "amistad"]
        seguidor = [(o, d) for o, d, a in arcos if a.tipo == "seguidor"]
        reglas.append(("Todo arco de tipo amistad corresponde a una amistad", len(amistad),
                       sum(d not in self.amigos.get(o, {}) for o, d in amistad)))
        reglas.append(("Los arcos de seguidor solo unen cuentas que no son amigas", len(seguidor),
                       sum(d in self.amigos.get(o, {}) for o, d in seguidor)))
        pares = list(self.aristas_amistad())

        def inter(o, d):
            a = self.salida.get(o, {}).get(d)
            return a.interacciones if a is not None and a.tipo == "amistad" else 0
        reglas.append(("El peso de cada amistad es la suma de sus dos arcos", len(pares),
                       sum(w != inter(a, b) + inter(b, a) for a, b, w in pares)))
        reglas.append(("La amistad es simétrica (a en amigos de b y b en amigos de a)", len(pares),
                       sum(self.amigos[b].get(a) != w for a, b, w in pares)))
        reglas.append(("Las listas de entrada y salida coinciden", len(arcos),
                       sum(self.entrada.get(d, {}).get(o) is not a for o, d, a in arcos)))
        refs = [x for c in self.cascadas.values() for x in c["aristas"]]
        reglas.append(("Las cascadas solo involucran usuarios existentes", len(refs),
                       sum(o not in self.usuarios or d not in self.usuarios for o, d, *_ in refs)))
        paginas = [u for u, at in self.usuarios.items() if at.get("tipo_cuenta") == "pagina"]
        reglas.append(("Las páginas institucionales no tienen amistades", len(paginas),
                       sum(bool(self.amigos.get(u)) for u in paginas)))
        return reglas
