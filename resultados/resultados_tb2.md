# Resultados del Trabajo Final (TB2)

## Corrección frente a NetworkX

| Prueba | Propio | NetworkX | Coincide | Tiempo (s) |
|---|---|---|---|---|
| Componentes conexas (DFS) | 27 | 27 | sí | 0.0041 |
| Componentes conexas (UFDS) | 27 | 27 | sí | 0.0129 |
| BFS desde U0524 (distancias) | 2094 | 2094 | sí | 0.0028 |
| SCC con lazos ≥ 5 (Kosaraju) | 806 | 806 | sí | 0.0034 |
| Orden topológico de la condensación (Kahn) | válido | DAG | sí | 0.0004 |
| MST de peso máximo (Kruskal) | 31633 | 31633 | sí | 0.0154 |
| Árbol máximo de la componente gigante (Prim) | 31586 | 31586 | sí | 0.0195 |
| Flujo máximo C10 → C01 (Edmonds-Karp) | 419 | 419 | sí | 0.874 |
| Bellman-Ford desde U0524 (costos mínimos) | 2094 | 2094 | sí | 0.0213 |
| Clique máximo de C10 (backtracking) | 18 | 18 | sí | 0.0033 |
| Modularidad de la segmentación (divide y vencerás) | 0.7518 | 0.7518 | sí | 0.1709 |

## Calidad del voraz

Voraz / óptimo = 99.4 % (40 evaluaciones frente a 755; 0.23 s frente a 5.30 s).

## Módulos

**M1** (Divide y vencerás (bisección por modularidad) + backtracking (Bron-Kerbosch); 0.263 s)
- La audiencia se divide en 21 segmentos (modularidad Q = 0.752; valores sobre 0.3 indican grupos bien definidos).
- Coinciden con las comunidades reales en un 92.8 % (NMI); UFDS con umbral 12 logra 66.0 %, por eso se usa divide y vencerás para segmentar.
- El segmento más grande (207 usuarios) es de Arequipa y su tema principal es Viajes y turismo: conviene adaptar el mensaje a ese interés.

**M2** (SCC (Kosaraju) + orden topológico (Kahn) sobre la condensación; 0.009 s)
- Hay 23 cámaras de eco con 1314 usuarios (62.6 %): grupos donde la información circula entre todos sus miembros. Pureza media 1.00.
- 2 cámaras no reenvían a otras (sumideros o aisladas): un mensaje no saldría de ellas por sí solo; conviene llegarles directamente.
- Las cámaras fuente (E12, E13, E23) emiten hacia las demás: publicar ahí primero aprovecha el orden topológico del flujo.

**M3** (Voraz CELF con presupuesto (ganancia marginal y ganancia/costo); 6.342 s)
- Con S/ 2 840 se espera llegar a unas 166 personas (S/ 17.14 por persona), contratando 5 cuentas.
- Elegir por número de seguidores llegaría a 107 personas (S/ 28.09 por persona): el voraz considera la audiencia NUEVA de cada cuenta.
- La mochila (PD) promete 332 personas, pero en la simulación llega a 111: suma audiencias que se repiten.
- Validación: en las 12 mejores candidatas el voraz logra el 99.4 % del óptimo exacto (40 evaluaciones frente a 755 de la fuerza bruta).

**M4** (BFS por niveles + Bellman-Ford con k saltos (costo −ln p); 0.083 s)
- La información puede llegar (por algún camino) a 2093 usuarios, pero en promedio solo alcanza a 64 (simulación de 200 escenarios).
- 204 usuarios la reciben con probabilidad ≥ 1.0 % en a lo más 3 saltos: es la audiencia realista sin pagar más difusión.
- La cadena más probable es U0524 → U1327 (20.0 %).

**M5** (Flujo máximo (Edmonds-Karp) y corte mínimo; esqueleto con Kruskal (MST máximo); 0.652 s)
- Del origen al destino pueden pasar como máximo 331 publicaciones al mes.
- El cuello de botella son 323 conexiones (108 unen regiones distintas): reforzar esos vínculos aumenta la difusión entre los grupos.
- En el esqueleto de amistades más fuertes (Kruskal), el puente principal es U1430 – U1783 (1 interacción).

**M6** (Orden topológico (Kahn) + PD sobre el árbol de la cascada; 0.001 s)
- El rumor llegó a 554 usuarios en 17 niveles de reenvío.
- Publicar el desmentido primero en U0524, U0810, U0028, U0243, U2068 cortaría 492 reenvíos posteriores (88.8 % de la cascada).

## Robustez ante ediciones

299 ediciones aplicadas y 1 rechazadas con mensaje; 42 ejecuciones de módulos, 0 fallos; 0 violaciones de consistencia; verificación con NetworkX al final: coincide.

## Escalabilidad

| V | E_A | E_F | BFS | Kosaraju | Divide y vencerás | Kruskal | Edmonds-Karp | Bellman-Ford (k=3) | CELF (R=100) |
|---|---|---|---|---|---|---|---|---|---|
| 250 | 1517 | 1751 | 0.0003 | 0.0003 | 0.0087 | 0.0010 | 0.0031 | 0.0006 | 0.0094 |
| 500 | 3769 | 4297 | 0.0007 | 0.0007 | 0.0261 | 0.0026 | 0.0184 | 0.0016 | 0.0270 |
| 1000 | 9858 | 12087 | 0.0018 | 0.0018 | 0.0628 | 0.0068 | 0.1378 | 0.0051 | 0.1127 |
| 1500 | 14757 | 19351 | 0.0027 | 0.0024 | 0.1058 | 0.0105 | 0.2731 | 0.0081 | 0.1182 |
| 2100 | 22707 | 31862 | 0.0043 | 0.0033 | 0.1667 | 0.0167 | 0.8557 | 0.0128 | 0.2611 |
