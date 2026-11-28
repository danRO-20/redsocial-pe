# RedSocial-PE — Diccionario de datos

Dataset sintético de una red social tipo Facebook con **2 100 cuentas** de Lima (900), Arequipa (600) y
Trujillo (600). Generado con `scripts/generar_dataset.py` (semilla fija `20261004`, reproducible). Ningún
registro corresponde a una persona real: los identificadores `U0001`–`U2100` son seudónimos y están barajados,
de modo que el identificador no revela la comunidad.

Todos los archivos son CSV en UTF-8 con BOM (se abren directamente en Excel) y se relacionan por `id_usuario`.

| Archivo | Filas | Papel en el grafo |
|---|---|---|
| `usuarios.csv` | 2 100 | Nodos |
| `amistades.csv` | 22 707 | Aristas no dirigidas (capa de amistad) |
| `flujos_informacion.csv` | 31 862 | Arcos dirigidos y ponderados (capa de flujo de información) |
| `cascadas.csv` | 16 477 | Arcos de 50 cascadas de propagación (cada cascada es un DAG) |
| `comunidades.csv` | 23 | Partición de referencia (*ground truth*) para validar |
| `posiciones.csv` | 2 100 | Coordenadas para dibujar el grafo en la interfaz (no se usan en los algoritmos) |

## usuarios.csv

| Columna | Tipo | Descripción | Rango / valores |
|---|---|---|---|
| `id_usuario` | texto | Identificador seudónimo | `U0001`–`U2100` |
| `tipo_cuenta` | texto | Tipo de cuenta | `persona` (2 031), `creador` (63), `pagina` (6) |
| `region` | texto | Región | `Lima`, `Arequipa`, `Trujillo` |
| `comunidad_ref` | texto | Comunidad de referencia. **Solo para validar**, nunca como entrada de los algoritmos | `C01`–`C23`; `SIN_COMUNIDAD` en páginas |
| `tema_interes` | texto | Tema principal de interés | 14 temas (p. ej., `Noticias locales`, `Fútbol`) |
| `perfil_actividad` | texto | Nivel de participación | `pasivo`, `regular`, `activo` |
| `edad` | entero | Edad en años (vacía en páginas) | 16–75 |
| `genero` | texto | Género (`NA` = no aplica, páginas) | `F`, `M`, `NA` |
| `antiguedad_dias` | entero | Días desde que creó la cuenta | 5–5 800 |
| `publicaciones_30d` | entero | Publicaciones en los últimos 30 días | 0–97 |
| `num_amigos` | entero | Grado en la capa de amistad | 0–107 |
| `seguidores` | entero | Cuentas que la siguen sin ser amigas | 0–420 |
| `siguiendo` | entero | Creadores o páginas que sigue | 0–23 |
| `interacciones_recibidas_90d` | entero | Reacciones, comentarios y compartidos recibidos (90 días) | 0–1 647 |
| `interacciones_realizadas_90d` | entero | Reacciones, comentarios y compartidos realizados (90 días) | 0–931 |
| `tarifa_campania_soles` | entero | Costo referencial de una publicación patrocinada (S/) | 10–930 |

## amistades.csv (grafo no dirigido)

| Columna | Tipo | Descripción | Rango |
|---|---|---|---|
| `usuario_a`, `usuario_b` | texto | Extremos de la amistad (`usuario_a` < `usuario_b`) | — |
| `anio_inicio` | entero | Año en que se creó la amistad | 2012–2026 |
| `interacciones_90d` | entero | Interacciones en ambos sentidos en 90 días (fuerza del lazo; peso para MST y UFDS) | 0–69 |

## flujos_informacion.csv (grafo dirigido y ponderado)

El arco `origen → destino` existe si el destino interactuó con publicaciones del origen en los últimos 90 días
o lo sigue: la información **fluye del origen al destino**.

| Columna | Tipo | Descripción | Rango |
|---|---|---|---|
| `origen`, `destino` | texto | Autor del contenido y usuario que lo recibe | — |
| `tipo_vinculo` | texto | Origen del arco | `amistad` (19 707), `seguidor` (12 155) |
| `interacciones_90d` | entero | Interacciones del destino con el origen (umbral de lazo fuerte: ≥ 5) | 1–43 |
| `prob_propagacion` | real | *p* = 1 − (1 − *p*₀)^interacciones, con *p*₀ = 0.00716 (modelo de Cascada Independiente) | 0.0072–0.2658 |
| `capacidad_mensual` | entero | ⌈interacciones / 3⌉: publicaciones al mes que el vínculo transmite (flujo máximo) | 1–15 |
| `costo_influencia` | real | −ln *p*: el camino de menor costo es la cadena de influencia más probable | 1.325–4.939 |

## cascadas.csv (50 DAG de propagación)

| Columna | Tipo | Descripción | Rango / valores |
|---|---|---|---|
| `id_cascada` | entero | Publicación | 1–50 |
| `id_semilla` | texto | Cuenta que publicó (12 páginas, 22 creadores y 16 personas) | — |
| `tema` | texto | Tema de la publicación | 11 temas |
| `veracidad` | texto | Noticia `falsa` (28) o `verificada` (22) | — |
| `origen`, `destino` | texto | El destino compartió después de recibirla del origen | — |
| `minuto_origen`, `minuto_destino` | real | Minutos desde la publicación, redondeados a 0.1 (`minuto_origen ≤ minuto_destino`) | 0–1 440 (24 h) |
| `tipo_arista` | texto | `activacion` (quien lo contagió) o `exposicion` (otra fuente previa) | — |

## comunidades.csv

| Columna | Tipo | Descripción | Rango |
|---|---|---|---|
| `id_comunidad` | texto | Comunidad de referencia | `C01`–`C23` |
| `region`, `tema` | texto | Región y tema de la comunidad | — |
| `tamano` | entero | Número de miembros | 45–168 |
| `nivel_atencion` | real | Parámetro del generador: el contenido fluye de comunidades de mayor atención a las de menor | 0.349–0.994 |

## Validación frente a Facebook real

| Métrica | RedSocial-PE | Referencia publicada |
|---|---|---|
| Usuarios en el componente gigante | 98.3 % | 99.91 % (Ugander et al., 2011) |
| Distancia media | 3.3 saltos | 4.74 (Backstrom et al., 2012) |
| Coeficiente de agrupamiento medio | 0.305 | 0.606 en ego-redes (McAuley y Leskovec, 2012) |
| Asortatividad de grado | +0.082 | positiva (Ugander et al., 2011) |
| Correlación de edad entre amigos | 0.451 | fuerte homofilia por edad (Ugander et al., 2011) |
| Modularidad de las comunidades | 0.750 | red globalmente modular (Ugander et al., 2011) |
