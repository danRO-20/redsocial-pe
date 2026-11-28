# RedSocial-PE · Planificador de campañas de salud pública

Trabajo Final de **1ACC0184 Complejidad Algorítmica** (UPC, 2026-20) · Caso de estudio 7: *Redes sociales y comunidades*.

Aplicativo con interfaz gráfica que modela una red social tipo Facebook de **2 100 usuarios** (Lima, Arequipa y
Trujillo) como un **grafo de dos capas** y ayuda al equipo de comunicación digital de una entidad de salud a decidir
cómo difundir una campaña y cómo contener un rumor. Todas las técnicas del curso están implementadas desde cero en
`redsocial/algoritmos/`; NetworkX se usa solo para dibujar y para verificar los resultados.

| Integrante | Código | Responsabilidad principal |
|---|---|---|
| Domingo Guillermo Aguirre Rodriguez | U20201C453 | Recorridos, caminos de influencia, flujo máximo y MST (M4, M5) |
| Nestor Daniel Rojas Ambicho | U20241F397 | Modelo de red editable, datos, SCC/orden topológico y rumores (M2, M6), interfaz |
| Rodolfo Martin Zavaleta Gutierrez | U20241F733 | Comunidades, UFDS, selección de cuentas y validación experimental (M1, M3) |

## Módulos

| Módulo | Pregunta del usuario | Técnica | Complejidad |
|---|---|---|---|
| M1 Segmentos | ¿Qué grupos forman mi audiencia? | Divide y vencerás (modularidad) + backtracking (Bron-Kerbosch); contraste con UFDS | ≈O((V+E) log V) |
| M2 Cámaras de eco | ¿Qué grupos están cerrados? | SCC (Kosaraju) + orden topológico (Kahn) | O(V+E) |
| M3 Campaña | ¿Con quién publicar con mi presupuesto? | Voraz CELF con presupuesto; contraste con mochila 0/1 (PD) y fuerza bruta | O(k·n·R·(V+E)) |
| M4 Alcance | ¿A quién y con qué probabilidad llega? | BFS + Bellman-Ford con k saltos (costo −ln p) + Floyd-Warshall | O(V+E), O(k·E), O(V³) |
| M5 Puentes | ¿Dónde se corta la información? | Flujo máximo (Edmonds-Karp) + corte mínimo + MST máximo (Kruskal/Prim) | O(V·E²) |
| M6 Rumores | ¿Dónde publicar el desmentido? | Orden topológico + programación dinámica en la cascada | O(Vc+Ec) |

**Editor de la red:** permite agregar o eliminar usuarios, amistades y arcos (también de forma masiva o cargando
otros CSV). Las operaciones inválidas se rechazan con un mensaje y la red no cambia; tras cada cambio, todos los
módulos se recalculan automáticamente sobre la red editada.

## Instalación y ejecución

Requiere Python 3.10 o superior.

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

El navegador se abre en `http://localhost:8501`.

## Pruebas y experimentos

```bash
python -m pytest -q                      # 30 pruebas: corrección vs NetworkX, robustez ante ediciones e interfaz
python scripts/validar_consistencia.py   # reglas de consistencia entre capas del dataset
python scripts/experimentos.py           # resultados/: verificación, calidad, robustez y escalabilidad
python scripts/generar_dataset.py        # regenera data/ (semilla fija 20261004: mismos datos)
```

## Estructura

```
app.py                      punto de entrada de la interfaz (Streamlit)
redsocial/
  red.py                    grafo de dos capas editable y reglas de consistencia
  datos.py                  carga, validación y exportación de los CSV
  servicios.py              casos de uso M1-M6 (validan entradas; nunca lanzan errores a la interfaz)
  validacion.py             verificación contra NetworkX y escalabilidad
  algoritmos/               implementaciones propias: recorridos, ufds, componentes, comunidades,
                            influencia, caminos, flujo, mst, cascadas
vistas/                     una página de la interfaz por módulo
tests/                      pruebas automáticas (pytest)
scripts/                    generador del dataset, consistencia y experimentos
data/                       dataset RedSocial-PE (5 CSV + diccionario LEEME.md)
```

## Dataset

RedSocial-PE es sintético y reproducible: no contiene datos personales reales (Ley N.° 29733). Ver `data/LEEME.md`.
