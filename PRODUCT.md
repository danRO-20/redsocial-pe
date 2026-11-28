# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Primario (confirmado por el usuario): el equipo de trabajo de comunicación y promoción de la salud de los
centros de salud públicos, que busca personas y cuentas para difundir campañas de prevención y desmentir
rumores en Lima, Arequipa y Trujillo con un presupuesto limitado. Saben de comunicación, no de grafos: necesitan
la decisión (a quién contratar, a qué grupo priorizar, dónde publicar el desmentido) en lenguaje claro.

Secundario (contexto de evaluación, no usuario final): el profesor del curso 1ACC0184, que revisa la app en una
exposición en vivo y prueba agregar o quitar nodos.

## Product Purpose

RedSocial-PE es un sistema de apoyo a decisiones para campañas de salud pública en redes sociales. Modela la red
como un grafo de dos capas (amistades e influencia/flujo de información) y responde seis preguntas con
algoritmos del curso: M1 segmentos de audiencia, M2 cámaras de eco, M3 campaña con presupuesto, M4 alcance y
cadenas de influencia, M5 puentes entre grupos y M6 contención de un rumor. El éxito es que el equipo tome una
decisión concreta y justificada en segundos, y que la app siga respondiendo bien aunque la red se edite.

## Positioning

- La red es editable en vivo (usuarios, amistades, arcos, cambios masivos) y todos los módulos se recalculan
  automáticamente por versión de la red; las operaciones inválidas se rechazan sin alterar la red.
- Cada resultado viene con la técnica, su complejidad, el tiempo medido y una "lectura para el equipo de
  comunicación" en lenguaje llano.
- Los algoritmos son implementación propia, verificados contra NetworkX (11 de 11 coincidencias) y con la
  calidad del voraz medida frente al óptimo exacto.

## Operating Context

- Se ejecuta localmente en una laptop: `python -m streamlit run app.py` (Python 3.12, Streamlit 1.67).
- Se presenta en una exposición en vivo y en un video de 12 minutos; el profesor anunció que quitará y agregará
  nodos y la app no debe fallar.
- Se entrega como Trabajo Final del curso (informe Word de ≤ 10 páginas + código + dataset en .zip) y en un
  repositorio Git con commits de los tres integrantes.

## Capabilities and Constraints

- Dataset sintético RedSocial-PE: 2 100 usuarios, ~22 700 amistades, ~31 900 arcos de flujo, 3 regiones.
- Solo técnicas del curso (sección 6 del enunciado): recorridos, D&V, backtracking, UFDS, SCC/orden
  topológico, voraces, programación dinámica, caminos mínimos, flujo máximo, MST. No PageRank ni Louvain.
- pandas < 3 (Smart App Control de Windows bloquea pandas 3); no modificar la seguridad del sistema.
- Interfaz y textos en español.
- No decidido: despliegue en un servidor; validación con datos reales.

## Brand Commitments

- Nombre: "RedSocial-PE · Salud pública", con logo propio (cruz de salud + red) en `vistas/recursos/`.
- Entidad genérica: no usa nombres, logos ni identidad de instituciones reales como MINSA o EsSalud
  (supuesto inferido; el usuario no lo ha confirmado).
- El usuario rechazó explícitamente los emojis como iconos y una interfaz plana de un solo color: debe verse
  como un producto profesional del sector salud.

## Evidence on Hand

- Datos: `data/` (5 CSV + `posiciones.csv` + `LEEME.md`).
- Resultados medidos: `resultados/resultados_tb2.md`, `resultados/resultados_tb2.json`, `escalabilidad.png`.
- Capturas de la interfaz: `resultados/capturas/`.
- Pruebas: `tests/` (30 pruebas, incluidas pruebas de la interfaz y de robustez ante ediciones).
- Ausentes (no inventar): usuarios reales, testimonios, métricas de campañas reales, despliegue en producción.

## Product Principles

1. La decisión antes que el número: cada pantalla dice qué hacer y por qué.
2. Nunca fallar ante una edición: validar, explicar el rechazo y recalcular solo.
3. Honestidad sobre los límites: los alcances son estimaciones probabilísticas sobre datos sintéticos.
4. Privacidad por diseño: datos seudonimizados, conforme a la Ley N.° 29733.
5. Todo resultado es verificable: técnica, complejidad y tiempo visibles.

## Accessibility & Inclusion

Sin estándar formal confirmado. Prácticas vigentes: textos en español claro, respeto de
`prefers-reduced-motion` y colores que no son la única vía de información (hay etiquetas y leyendas).
