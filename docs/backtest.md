---
tags: [modelo, backtest]
estado: generado
fecha: 2026-12-14
---

# Backtest walk-forward

> Volver a [[Inicio]] · Contexto: [[arquitectura]] · [[decisiones]]

Las métricas se calculan solo en días con señal (probabilidad fuera de 0.45–0.55); las líneas base se evalúan en exactamente esos mismos días.

## Nocturna (16:30 ET)

### VOO

| Período | Modelo | Días | Señal | Acierto (IC 95 %) | AUC | Brier | Cobertura CQR 80 % | Sin CQR | Ancho | Siempre alza | Ayer | Futuros |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2016 | lightgbm_calibrado | 252 | 13.9 % | 51.4 % (35.6 %–67.0 %) | 0.471 | 0.252 | 94.3 % | 85.7 % | 1.1 % | 51.4 % | 51.4 % | — |
| 2016 | logistica | 252 | 63.9 % | 47.8 % (40.3 %–55.5 %) | 0.488 | 0.280 | 84.5 % | 69.6 % | 1.2 % | 57.1 % | 49.1 % | — |
| 2017 | lightgbm_calibrado | 251 | 5.6 % | 71.4 % (45.4 %–88.3 %) | 0.500 | 0.230 | 92.9 % | 92.9 % | 0.9 % | 71.4 % | 35.7 % | — |
| 2017 | logistica | 251 | 29.9 % | 48.0 % (37.1 %–59.1 %) | 0.469 | 0.260 | 92.0 % | 86.7 % | 0.8 % | 49.3 % | 58.7 % | — |
| 2018 | lightgbm_calibrado | 251 | 47.8 % | 55.0 % (46.1 %–63.6 %) | 0.462 | 0.248 | 73.3 % | 73.3 % | 1.2 % | 55.0 % | 46.7 % | — |
| 2018 | logistica | 251 | 80.5 % | 57.9 % (51.0 %–64.5 %) | 0.603 | 0.239 | 72.3 % | 71.8 % | 1.1 % | 57.9 % | 42.6 % | — |
| 2019 | lightgbm_calibrado | 252 | 67.1 % | 58.6 % (51.0 %–65.7 %) | 0.523 | 0.243 | 74.6 % | 62.7 % | 1.0 % | 58.6 % | 48.5 % | — |
| 2019 | logistica | 252 | 73.8 % | 58.6 % (51.4 %–65.4 %) | 0.565 | 0.242 | 73.7 % | 61.8 % | 1.0 % | 59.7 % | 50.5 % | — |
| 2020 | lightgbm_calibrado | 253 | 94.9 % | 58.8 % (52.4 %–64.8 %) | 0.553 | 0.242 | 72.5 % | 65.8 % | 1.9 % | 58.8 % | 42.5 % | — |
| 2020 | logistica | 253 | 91.7 % | 57.8 % (51.3 %–63.9 %) | 0.525 | 0.269 | 71.1 % | 64.7 % | 1.9 % | 57.8 % | 41.8 % | — |
| 2021 | lightgbm_calibrado | 252 | 87.3 % | 62.3 % (55.7 %–68.4 %) | 0.504 | 0.238 | 89.5 % | 80.0 % | 1.4 % | 62.3 % | 52.7 % | — |
| 2021 | logistica | 252 | 92.5 % | 61.4 % (55.0 %–67.4 %) | 0.528 | 0.236 | 90.1 % | 79.4 % | 1.4 % | 61.8 % | 53.2 % | — |
| 2022 | lightgbm_calibrado | 251 | 91.2 % | 47.2 % (40.8 %–53.6 %) | 0.552 | 0.259 | 78.2 % | 72.5 % | 2.0 % | 47.2 % | 47.6 % | — |
| 2022 | logistica | 251 | 78.1 % | 50.5 % (43.6 %–57.4 %) | 0.564 | 0.265 | 75.0 % | 69.4 % | 2.0 % | 48.5 % | 47.4 % | — |
| 2023 | lightgbm_calibrado | 250 | 51.6 % | 55.8 % (47.2 %–64.1 %) | 0.485 | 0.247 | 81.4 % | 75.2 % | 1.2 % | 55.8 % | 41.1 % | — |
| 2023 | logistica | 250 | 47.6 % | 50.4 % (41.6 %–59.2 %) | 0.474 | 0.259 | 79.8 % | 69.7 % | 1.2 % | 49.6 % | 54.6 % | — |
| 2024 | lightgbm_calibrado | 252 | 32.1 % | 64.2 % (53.3 %–73.8 %) | 0.653 | 0.234 | 80.2 % | 75.3 % | 1.1 % | 64.2 % | 56.8 % | — |
| 2024 | logistica | 252 | 25.4 % | 56.2 % (44.1 %–67.7 %) | 0.591 | 0.247 | 78.1 % | 70.3 % | 1.2 % | 60.9 % | 57.8 % | — |
| 2025 | lightgbm_calibrado | 250 | 76.8 % | 58.9 % (51.8 %–65.6 %) | 0.348 | 0.244 | 79.2 % | 72.4 % | 1.4 % | 58.9 % | 63.0 % | — |
| 2025 | logistica | 250 | 59.2 % | 54.7 % (46.7 %–62.5 %) | 0.505 | 0.251 | 81.8 % | 78.4 % | 1.5 % | 58.1 % | 61.5 % | — |
| 2026 | lightgbm_calibrado | 238 | 98.7 % | 55.7 % (49.4 %–62.0 %) | 0.453 | 0.247 | 77.0 % | 70.2 % | 1.3 % | 55.7 % | 47.7 % | — |
| 2026 | logistica | 238 | 73.1 % | 54.0 % (46.6 %–61.3 %) | 0.467 | 0.256 | 76.4 % | 69.0 % | 1.3 % | 54.0 % | 46.0 % | — |
| Total | lightgbm_calibrado | 2752 | 60.5 % | 56.9 % (54.5 %–59.3 %) | 0.494 | 0.245 | 78.9 % | 72.1 % | 1.4 % | 56.9 % | 49.3 % | — |
| Total | logistica | 2752 | 65.0 % | 55.1 % (52.8 %–57.4 %) | 0.538 | 0.254 | 78.7 % | 71.1 % | 1.4 % | 56.3 % | 49.7 % | — |

Conclusión: El LightGBM no demuestra una mejora estadísticamente clara sobre las líneas base con su IC de Wilson; no debe presentarse como ventaja.

### ES (proxy SPY)

| Período | Modelo | Días | Señal | Acierto (IC 95 %) | AUC | Brier | Cobertura CQR 80 % | Sin CQR | Ancho | Siempre alza | Ayer | Futuros |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2016 | lightgbm_calibrado | 252 | 23.4 % | 54.2 % (41.7 %–66.3 %) | 0.522 | 0.248 | 88.1 % | 76.3 % | 1.1 % | 54.2 % | 45.8 % | — |
| 2016 | logistica | 252 | 67.5 % | 50.0 % (42.6 %–57.4 %) | 0.455 | 0.277 | 84.7 % | 70.0 % | 1.2 % | 54.7 % | 48.8 % | — |
| 2017 | lightgbm_calibrado | 251 | 6.4 % | 56.2 % (33.2 %–76.9 %) | 0.603 | 0.245 | 68.8 % | 68.8 % | 0.9 % | 56.2 % | 31.2 % | — |
| 2017 | logistica | 251 | 31.5 % | 54.4 % (43.5 %–65.0 %) | 0.529 | 0.251 | 88.6 % | 82.3 % | 0.8 % | 48.1 % | 53.2 % | — |
| 2018 | lightgbm_calibrado | 251 | 26.7 % | 49.3 % (37.7 %–60.9 %) | 0.451 | 0.254 | 73.1 % | 70.1 % | 0.9 % | 49.3 % | 46.3 % | — |
| 2018 | logistica | 251 | 78.5 % | 59.9 % (52.9 %–66.5 %) | 0.606 | 0.234 | 73.1 % | 70.1 % | 1.1 % | 58.9 % | 42.6 % | — |
| 2019 | lightgbm_calibrado | 252 | 58.7 % | 57.4 % (49.4 %–65.1 %) | 0.477 | 0.245 | 73.0 % | 58.1 % | 1.0 % | 57.4 % | 50.7 % | — |
| 2019 | logistica | 252 | 74.2 % | 55.1 % (47.9 %–62.0 %) | 0.527 | 0.248 | 73.3 % | 57.8 % | 1.0 % | 61.0 % | 51.9 % | — |
| 2020 | lightgbm_calibrado | 253 | 89.3 % | 58.8 % (52.3 %–65.1 %) | 0.480 | 0.243 | 72.6 % | 67.3 % | 2.0 % | 58.8 % | 41.2 % | — |
| 2020 | logistica | 253 | 84.6 % | 57.0 % (50.3 %–63.5 %) | 0.567 | 0.270 | 69.2 % | 64.5 % | 1.9 % | 55.6 % | 39.3 % | — |
| 2021 | lightgbm_calibrado | 252 | 96.4 % | 61.3 % (55.1 %–67.2 %) | 0.493 | 0.240 | 90.1 % | 77.0 % | 1.4 % | 61.3 % | 52.3 % | — |
| 2021 | logistica | 252 | 94.4 % | 59.2 % (52.9 %–65.3 %) | 0.536 | 0.241 | 90.3 % | 78.6 % | 1.4 % | 60.1 % | 52.1 % | — |
| 2022 | lightgbm_calibrado | 251 | 98.0 % | 45.9 % (39.8 %–52.2 %) | 0.548 | 0.261 | 78.0 % | 67.9 % | 1.9 % | 45.9 % | 45.5 % | — |
| 2022 | logistica | 251 | 78.1 % | 52.6 % (45.6 %–59.4 %) | 0.596 | 0.264 | 76.5 % | 67.3 % | 2.0 % | 48.0 % | 46.4 % | — |
| 2023 | lightgbm_calibrado | 250 | 53.6 % | 51.5 % (43.1 %–59.8 %) | 0.488 | 0.253 | 79.1 % | 75.4 % | 1.1 % | 51.5 % | 47.0 % | — |
| 2023 | logistica | 250 | 44.0 % | 49.1 % (39.9 %–58.3 %) | 0.491 | 0.259 | 79.1 % | 72.7 % | 1.1 % | 50.0 % | 53.6 % | — |
| 2024 | lightgbm_calibrado | 252 | 28.6 % | 72.2 % (61.0 %–81.2 %) | 0.639 | 0.224 | 76.4 % | 72.2 % | 1.2 % | 72.2 % | 54.2 % | — |
| 2024 | logistica | 252 | 27.4 % | 60.9 % (49.1 %–71.5 %) | 0.581 | 0.241 | 76.8 % | 66.7 % | 1.2 % | 62.3 % | 44.9 % | — |
| 2025 | lightgbm_calibrado | 250 | 57.2 % | 57.3 % (49.1 %–65.2 %) | 0.393 | 0.246 | 78.3 % | 71.3 % | 1.3 % | 57.3 % | 62.2 % | — |
| 2025 | logistica | 250 | 58.0 % | 56.6 % (48.4 %–64.3 %) | 0.490 | 0.250 | 79.3 % | 76.6 % | 1.5 % | 59.3 % | 58.6 % | — |
| 2026 | lightgbm_calibrado | 238 | 92.0 % | 55.7 % (49.1 %–62.1 %) | 0.478 | 0.247 | 76.7 % | 69.9 % | 1.3 % | 55.7 % | 46.6 % | — |
| 2026 | logistica | 238 | 71.0 % | 55.0 % (47.5 %–62.3 %) | 0.473 | 0.254 | 74.6 % | 68.0 % | 1.3 % | 54.4 % | 46.7 % | — |
| Total | lightgbm_calibrado | 2752 | 57.2 % | 55.9 % (53.4 %–58.3 %) | 0.482 | 0.247 | 78.6 % | 70.1 % | 1.4 % | 55.9 % | 48.5 % | — |
| Total | logistica | 2752 | 64.5 % | 55.6 % (53.3 %–57.9 %) | 0.540 | 0.254 | 78.3 % | 69.8 % | 1.4 % | 56.0 % | 48.4 % | — |

Conclusión: El LightGBM no demuestra una mejora estadísticamente clara sobre las líneas base con su IC de Wilson; no debe presentarse como ventaja.

## Premarket (08:45 ET)

### VOO

| Período | Modelo | Días | Señal | Acierto (IC 95 %) | AUC | Brier | Cobertura CQR 80 % | Sin CQR | Ancho | Siempre alza | Ayer | Futuros |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025Q1 | lightgbm_calibrado | 60 | 100.0 % | 51.7 % (39.3 %–63.8 %) | 0.500 | 0.259 | 75.0 % | 68.3 % | 1.3 % | 51.7 % | 61.7 % | 80.0 % |
| 2025Q1 | logistica | 60 | 91.7 % | 69.1 % (56.0 %–79.7 %) | 0.836 | 0.225 | 78.2 % | 74.5 % | 1.3 % | 56.4 % | 61.8 % | 78.2 % |
| 2025Q1 | sigue_futuros_lightgbm_calibrado | 60 | 100.0 % | 80.0 % (68.2 %–88.2 %) | 0.798 | 0.160 | 75.0 % | 68.3 % | 1.3 % | 51.7 % | 61.7 % | 80.0 % |
| 2025Q1 | sigue_futuros_logistica | 60 | 90.0 % | 81.5 % (69.2 %–89.6 %) | 0.841 | 0.156 | 72.2 % | 68.5 % | 1.3 % | 51.9 % | 61.1 % | 81.5 % |
| 2025Q2 | lightgbm_calibrado | 62 | 80.6 % | 88.0 % (76.2 %–94.4 %) | 0.907 | 0.176 | 64.0 % | 42.0 % | 1.0 % | 66.0 % | 66.0 % | 88.0 % |
| 2025Q2 | logistica | 62 | 96.8 % | 85.0 % (73.9 %–91.9 %) | 0.939 | 0.116 | 65.0 % | 43.3 % | 1.0 % | 56.7 % | 65.0 % | 85.0 % |
| 2025Q2 | sigue_futuros_lightgbm_calibrado | 62 | 100.0 % | 85.5 % (74.7 %–92.2 %) | 0.853 | 0.125 | 66.1 % | 45.2 % | 1.0 % | 58.1 % | 66.1 % | 85.5 % |
| 2025Q2 | sigue_futuros_logistica | 62 | 98.4 % | 73.8 % (61.6 %–83.2 %) | 0.826 | 0.196 | 65.6 % | 44.3 % | 1.0 % | 57.4 % | 65.6 % | 85.2 % |
| 2025Q3 | lightgbm_calibrado | 64 | 89.1 % | 91.2 % (81.1 %–96.2 %) | 0.932 | 0.112 | 78.9 % | 75.4 % | 0.8 % | 68.4 % | 64.9 % | 91.2 % |
| 2025Q3 | logistica | 64 | 93.8 % | 81.7 % (70.1 %–89.4 %) | 0.886 | 0.123 | 78.3 % | 75.0 % | 0.8 % | 66.7 % | 68.3 % | 85.0 % |
| 2025Q3 | sigue_futuros_lightgbm_calibrado | 64 | 100.0 % | 85.9 % (75.4 %–92.4 %) | 0.943 | 0.105 | 79.7 % | 76.6 % | 0.7 % | 68.8 % | 67.2 % | 85.9 % |
| 2025Q3 | sigue_futuros_logistica | 64 | 100.0 % | 85.9 % (75.4 %–92.4 %) | 0.899 | 0.111 | 79.7 % | 76.6 % | 0.7 % | 68.8 % | 67.2 % | 85.9 % |
| 2025Q4 | lightgbm_calibrado | 64 | 90.6 % | 87.9 % (77.1 %–94.0 %) | 0.886 | 0.121 | 75.9 % | 72.4 % | 0.9 % | 62.1 % | 56.9 % | 87.9 % |
| 2025Q4 | logistica | 64 | 93.8 % | 83.3 % (72.0 %–90.7 %) | 0.881 | 0.117 | 73.3 % | 70.0 % | 0.8 % | 60.0 % | 60.0 % | 88.3 % |
| 2025Q4 | sigue_futuros_lightgbm_calibrado | 64 | 100.0 % | 85.9 % (75.4 %–92.4 %) | 0.872 | 0.119 | 75.0 % | 70.3 % | 0.8 % | 60.9 % | 57.8 % | 85.9 % |
| 2025Q4 | sigue_futuros_logistica | 64 | 100.0 % | 85.9 % (75.4 %–92.4 %) | 0.898 | 0.112 | 75.0 % | 70.3 % | 0.8 % | 60.9 % | 57.8 % | 85.9 % |
| 2026Q1 | lightgbm_calibrado | 61 | 93.4 % | 84.2 % (72.6 %–91.5 %) | 0.891 | 0.138 | 82.5 % | 73.7 % | 1.0 % | 52.6 % | 47.4 % | 87.7 % |
| 2026Q1 | logistica | 61 | 91.8 % | 71.4 % (58.5 %–81.6 %) | 0.805 | 0.205 | 76.8 % | 69.6 % | 0.9 % | 57.1 % | 48.2 % | 85.7 % |
| 2026Q1 | sigue_futuros_lightgbm_calibrado | 61 | 100.0 % | 85.2 % (74.3 %–92.0 %) | 0.915 | 0.122 | 78.7 % | 70.5 % | 0.9 % | 54.1 % | 47.5 % | 85.2 % |
| 2026Q1 | sigue_futuros_logistica | 61 | 96.7 % | 83.1 % (71.5 %–90.5 %) | 0.879 | 0.147 | 78.0 % | 69.5 % | 0.9 % | 55.9 % | 45.8 % | 84.7 % |
| 2026Q2 | lightgbm_calibrado | 62 | 100.0 % | 88.7 % (78.5 %–94.4 %) | 0.959 | 0.083 | 91.9 % | 72.6 % | 1.0 % | 58.1 % | 45.2 % | 87.1 % |
| 2026Q2 | logistica | 62 | 96.8 % | 88.3 % (77.8 %–94.2 %) | 0.973 | 0.083 | 91.7 % | 71.7 % | 1.0 % | 58.3 % | 45.0 % | 86.7 % |
| 2026Q2 | sigue_futuros_lightgbm_calibrado | 62 | 100.0 % | 87.1 % (76.6 %–93.3 %) | 0.941 | 0.090 | 91.9 % | 72.6 % | 1.0 % | 58.1 % | 45.2 % | 87.1 % |
| 2026Q2 | sigue_futuros_logistica | 62 | 90.3 % | 91.1 % (80.7 %–96.1 %) | 0.935 | 0.090 | 91.1 % | 71.4 % | 1.0 % | 57.1 % | 44.6 % | 89.3 % |
| 2026Q3 | lightgbm_calibrado | 64 | 96.9 % | 85.5 % (74.7 %–92.2 %) | 0.920 | 0.102 | 83.9 % | 72.6 % | 0.6 % | 59.7 % | 51.6 % | 87.1 % |
| 2026Q3 | logistica | 64 | 93.8 % | 85.0 % (73.9 %–91.9 %) | 0.935 | 0.100 | 85.0 % | 75.0 % | 0.6 % | 60.0 % | 53.3 % | 88.3 % |
| 2026Q3 | sigue_futuros_lightgbm_calibrado | 64 | 98.4 % | 87.3 % (76.9 %–93.4 %) | 0.942 | 0.093 | 84.1 % | 73.0 % | 0.6 % | 60.3 % | 50.8 % | 87.3 % |
| 2026Q3 | sigue_futuros_logistica | 64 | 98.4 % | 84.1 % (73.2 %–91.1 %) | 0.938 | 0.103 | 82.5 % | 71.4 % | 0.6 % | 58.7 % | 49.2 % | 88.9 % |
| 2026Q4 | lightgbm_calibrado | 51 | 98.0 % | 84.0 % (71.5 %–91.7 %) | 0.915 | 0.121 | 80.0 % | 74.0 % | 0.8 % | 50.0 % | 48.0 % | 86.0 % |
| 2026Q4 | logistica | 51 | 98.0 % | 88.0 % (76.2 %–94.4 %) | 0.925 | 0.105 | 80.0 % | 74.0 % | 0.8 % | 50.0 % | 48.0 % | 86.0 % |
| 2026Q4 | sigue_futuros_lightgbm_calibrado | 51 | 100.0 % | 86.3 % (74.3 %–93.2 %) | 0.955 | 0.103 | 80.4 % | 74.5 % | 0.8 % | 49.0 % | 47.1 % | 86.3 % |
| 2026Q4 | sigue_futuros_logistica | 51 | 96.1 % | 85.7 % (73.3 %–92.9 %) | 0.930 | 0.101 | 79.6 % | 73.5 % | 0.8 % | 49.0 % | 46.9 % | 87.8 % |
| Total | lightgbm_calibrado | 488 | 93.4 % | 82.5 % (78.7 %–85.7 %) | 0.884 | 0.138 | 79.4 % | 69.3 % | 0.9 % | 58.6 % | 55.0 % | 86.8 % |
| Total | logistica | 488 | 94.5 % | 81.6 % (77.8 %–84.8 %) | 0.888 | 0.133 | 78.5 % | 69.0 % | 0.9 % | 58.4 % | 56.4 % | 85.5 % |
| Total | sigue_futuros_lightgbm_calibrado | 488 | 99.8 % | 85.4 % (82.0 %–88.3 %) | 0.910 | 0.115 | 78.9 % | 68.8 % | 0.9 % | 57.9 % | 55.6 % | 85.4 % |
| Total | sigue_futuros_logistica | 488 | 96.3 % | 83.8 % (80.2 %–86.9 %) | 0.892 | 0.127 | 77.9 % | 68.1 % | 0.9 % | 57.9 % | 55.1 % | 86.2 % |

Conclusión: El LightGBM no demuestra una mejora estadísticamente clara sobre las líneas base con su IC de Wilson; no debe presentarse como ventaja.

### ES (proxy SPY)

| Período | Modelo | Días | Señal | Acierto (IC 95 %) | AUC | Brier | Cobertura CQR 80 % | Sin CQR | Ancho | Siempre alza | Ayer | Futuros |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025Q1 | lightgbm_calibrado | 60 | 100.0 % | 53.3 % (40.9 %–65.4 %) | 0.500 | 0.250 | 73.3 % | 68.3 % | 1.3 % | 53.3 % | 60.0 % | 78.3 % |
| 2025Q1 | logistica | 60 | 93.3 % | 78.6 % (66.2 %–87.3 %) | 0.827 | 0.169 | 73.2 % | 67.9 % | 1.3 % | 57.1 % | 58.9 % | 76.8 % |
| 2025Q1 | sigue_futuros_lightgbm_calibrado | 60 | 100.0 % | 78.3 % (66.4 %–86.9 %) | 0.779 | 0.172 | 73.3 % | 68.3 % | 1.3 % | 53.3 % | 60.0 % | 78.3 % |
| 2025Q1 | sigue_futuros_logistica | 60 | 95.0 % | 78.9 % (66.7 %–87.5 %) | 0.816 | 0.178 | 73.7 % | 68.4 % | 1.3 % | 54.4 % | 59.6 % | 78.9 % |
| 2025Q2 | lightgbm_calibrado | 62 | 80.6 % | 92.0 % (81.2 %–96.8 %) | 0.948 | 0.184 | 60.0 % | 48.0 % | 1.0 % | 60.0 % | 60.0 % | 92.0 % |
| 2025Q2 | logistica | 62 | 98.4 % | 80.3 % (68.7 %–88.4 %) | 0.953 | 0.146 | 63.9 % | 47.5 % | 1.0 % | 55.7 % | 65.6 % | 86.9 % |
| 2025Q2 | sigue_futuros_lightgbm_calibrado | 62 | 100.0 % | 87.1 % (76.6 %–93.3 %) | 0.870 | 0.116 | 64.5 % | 48.4 % | 1.0 % | 56.5 % | 64.5 % | 87.1 % |
| 2025Q2 | sigue_futuros_logistica | 62 | 100.0 % | 87.1 % (76.6 %–93.3 %) | 0.889 | 0.122 | 64.5 % | 48.4 % | 1.0 % | 56.5 % | 64.5 % | 87.1 % |
| 2025Q3 | lightgbm_calibrado | 64 | 96.9 % | 88.7 % (78.5 %–94.4 %) | 0.933 | 0.128 | 79.0 % | 75.8 % | 0.7 % | 67.7 % | 64.5 % | 88.7 % |
| 2025Q3 | logistica | 64 | 93.8 % | 85.0 % (73.9 %–91.9 %) | 0.858 | 0.120 | 78.3 % | 75.0 % | 0.7 % | 70.0 % | 65.0 % | 90.0 % |
| 2025Q3 | sigue_futuros_lightgbm_calibrado | 64 | 100.0 % | 87.5 % (77.2 %–93.5 %) | 0.919 | 0.102 | 79.7 % | 76.6 % | 0.7 % | 67.2 % | 65.6 % | 87.5 % |
| 2025Q3 | sigue_futuros_logistica | 64 | 100.0 % | 87.5 % (77.2 %–93.5 %) | 0.895 | 0.103 | 79.7 % | 76.6 % | 0.7 % | 67.2 % | 65.6 % | 87.5 % |
| 2025Q4 | lightgbm_calibrado | 64 | 100.0 % | 85.9 % (75.4 %–92.4 %) | 0.896 | 0.129 | 79.7 % | 75.0 % | 0.8 % | 60.9 % | 57.8 % | 85.9 % |
| 2025Q4 | logistica | 64 | 98.4 % | 82.5 % (71.4 %–90.0 %) | 0.861 | 0.130 | 79.4 % | 74.6 % | 0.8 % | 60.3 % | 57.1 % | 85.7 % |
| 2025Q4 | sigue_futuros_lightgbm_calibrado | 64 | 100.0 % | 85.9 % (75.4 %–92.4 %) | 0.876 | 0.118 | 79.7 % | 75.0 % | 0.8 % | 60.9 % | 57.8 % | 85.9 % |
| 2025Q4 | sigue_futuros_logistica | 64 | 98.4 % | 87.3 % (76.9 %–93.4 %) | 0.905 | 0.105 | 81.0 % | 76.2 % | 0.8 % | 60.3 % | 57.1 % | 87.3 % |
| 2026Q1 | lightgbm_calibrado | 61 | 98.4 % | 83.3 % (72.0 %–90.7 %) | 0.887 | 0.141 | 80.0 % | 71.7 % | 0.9 % | 55.0 % | 48.3 % | 85.0 % |
| 2026Q1 | logistica | 61 | 93.4 % | 70.2 % (57.3 %–80.5 %) | 0.852 | 0.217 | 77.2 % | 71.9 % | 0.9 % | 52.6 % | 47.4 % | 87.7 % |
| 2026Q1 | sigue_futuros_lightgbm_calibrado | 61 | 100.0 % | 85.2 % (74.3 %–92.0 %) | 0.918 | 0.120 | 78.7 % | 70.5 % | 0.9 % | 54.1 % | 47.5 % | 85.2 % |
| 2026Q1 | sigue_futuros_logistica | 61 | 96.7 % | 83.1 % (71.5 %–90.5 %) | 0.909 | 0.131 | 79.7 % | 71.2 % | 0.9 % | 54.2 % | 45.8 % | 86.4 % |
| 2026Q2 | lightgbm_calibrado | 62 | 98.4 % | 91.8 % (82.2 %–96.4 %) | 0.958 | 0.082 | 93.4 % | 82.0 % | 1.0 % | 60.7 % | 44.3 % | 90.2 % |
| 2026Q2 | logistica | 62 | 91.9 % | 87.7 % (76.8 %–93.9 %) | 0.963 | 0.081 | 93.0 % | 80.7 % | 1.0 % | 63.2 % | 42.1 % | 87.7 % |
| 2026Q2 | sigue_futuros_lightgbm_calibrado | 62 | 100.0 % | 88.7 % (78.5 %–94.4 %) | 0.954 | 0.085 | 93.5 % | 82.3 % | 0.9 % | 59.7 % | 43.5 % | 88.7 % |
| 2026Q2 | sigue_futuros_logistica | 62 | 91.9 % | 93.0 % (83.3 %–97.2 %) | 0.968 | 0.074 | 93.0 % | 82.5 % | 1.0 % | 61.4 % | 43.9 % | 94.7 % |
| 2026Q3 | lightgbm_calibrado | 64 | 98.4 % | 85.7 % (75.0 %–92.3 %) | 0.922 | 0.109 | 74.6 % | 69.8 % | 0.6 % | 60.3 % | 50.8 % | 87.3 % |
| 2026Q3 | logistica | 64 | 93.8 % | 88.3 % (77.8 %–94.2 %) | 0.938 | 0.095 | 76.7 % | 71.7 % | 0.6 % | 61.7 % | 50.0 % | 86.7 % |
| 2026Q3 | sigue_futuros_lightgbm_calibrado | 64 | 98.4 % | 87.3 % (76.9 %–93.4 %) | 0.942 | 0.095 | 76.2 % | 71.4 % | 0.6 % | 60.3 % | 50.8 % | 87.3 % |
| 2026Q3 | sigue_futuros_logistica | 64 | 96.9 % | 83.9 % (72.8 %–91.0 %) | 0.927 | 0.117 | 77.4 % | 72.6 % | 0.6 % | 61.3 % | 51.6 % | 88.7 % |
| 2026Q4 | lightgbm_calibrado | 51 | 100.0 % | 84.3 % (72.0 %–91.8 %) | 0.903 | 0.117 | 82.4 % | 78.4 % | 0.9 % | 51.0 % | 49.0 % | 84.3 % |
| 2026Q4 | logistica | 51 | 96.1 % | 85.7 % (73.3 %–92.9 %) | 0.938 | 0.100 | 81.6 % | 77.6 % | 0.9 % | 51.0 % | 46.9 % | 87.8 % |
| 2026Q4 | sigue_futuros_lightgbm_calibrado | 51 | 100.0 % | 84.3 % (72.0 %–91.8 %) | 0.943 | 0.107 | 82.4 % | 78.4 % | 0.9 % | 51.0 % | 49.0 % | 84.3 % |
| 2026Q4 | sigue_futuros_logistica | 51 | 96.1 % | 83.7 % (71.0 %–91.5 %) | 0.925 | 0.106 | 81.6 % | 77.6 % | 0.9 % | 49.0 % | 49.0 % | 85.7 % |
| Total | lightgbm_calibrado | 488 | 96.5 % | 83.0 % (79.4 %–86.1 %) | 0.886 | 0.142 | 78.1 % | 71.5 % | 0.9 % | 58.8 % | 54.4 % | 86.4 % |
| Total | logistica | 488 | 94.9 % | 82.3 % (78.6 %–85.5 %) | 0.887 | 0.132 | 77.8 % | 70.6 % | 0.9 % | 59.2 % | 54.4 % | 86.2 % |
| Total | sigue_futuros_lightgbm_calibrado | 488 | 99.8 % | 85.6 % (82.2 %–88.5 %) | 0.908 | 0.114 | 78.4 % | 71.3 % | 0.9 % | 58.1 % | 55.0 % | 85.6 % |
| Total | sigue_futuros_logistica | 488 | 96.9 % | 85.6 % (82.2 %–88.5 %) | 0.902 | 0.117 | 78.6 % | 71.5 % | 0.9 % | 58.4 % | 55.0 % | 87.1 % |

Conclusión: El LightGBM no demuestra una mejora estadísticamente clara sobre las líneas base con su IC de Wilson; no debe presentarse como ventaja.

## Qué usa la app

La selección exige que el modelo supere a la mejor línea base en los mismos días con señal y que el límite inferior del IC 95 % de Wilson también la supere.

| Objetivo y momento | Elección | Evidencia |
|---|---|---|
| voo:nocturna | baseline_siempre_alza | modelo 56.9 %; base 56.9 %; IC inferior 54.5 %. |
| es_proxy:nocturna | baseline_siempre_alza | modelo 55.9 %; base 55.9 %; IC inferior 53.4 %. |
| voo:premarket | baseline_futuros | modelo 85.4 %; base 85.4 %; IC inferior 82.0 %. |
| es_proxy:premarket | baseline_futuros | modelo 85.6 %; base 85.6 %; IC inferior 82.2 %. |

## Intradía: ¿cierra arriba del precio actual?

El backtest intradía formula, en cada corte entre 10:30 y 15:30 ET, si VOO cerrará la sesión de las 16:00 ET por encima del precio conocido en ese momento. El objetivo es binario (`sube_al_cierre`) y conserva también el retorno porcentual hasta el cierre para auditoría.

Las variables incluyen retornos desde apertura y desde el cierre previo, el hueco de apertura, retornos de una y dos horas, rango y posición dentro del rango observado, volumen acumulado relativo a los 20 días previos, nivel y variación diaria del VIX, retorno horario de ES, retorno de ayer, minutos hasta el cierre y día de la semana.

La regla anti *look-ahead* es estricta: las barras de VOO usadas como variables tienen inicio anterior al corte; para ES y VIX solo se permiten barras cuyo inicio sea como máximo el corte menos una hora. La barra VOO de 15:30 solo proporciona el cierre/objetivo; no se usa como variable. Se eliminan sesiones VOO incompletas, sin la barra de 15:30 o con menos de siete barras.

La evaluación es walk-forward expansiva por meses: para un mes de prueba, el entrenamiento contiene exclusivamente días anteriores a su primer día y comienza después de 250 días históricos. Se comparan una regresión logística con imputación y escalado, y un LightGBM pequeño calibrado temporalmente. Las líneas base son siempre predecir subida, momentum (retorno desde apertura positivo) y reversión (lo contrario). Un modelo solo “SUPERA” una base cuando el límite inferior de Wilson al 95 % supera el acierto puntual de la mejor base.

### Resultado (2026-12-15)

Datos: barras de 1 h de Yahoo Finance de 2024-01-19 a 2026-12-15 (≈ 3 años; Yahoo no da más historia horaria). 463 días de prueba × 6 cortes = 2778 predicciones.

| Modelo | Acierto total (IC 95 %) | AUC |
|---|---|---:|
| Logística | 51,8 % (49,9–53,7 %) | 0,516 |
| LightGBM | 51,7 % (49,9–53,6 %) | 0,513 |
| Siempre sube | 51,2 % | — |
| Momentum | 48,2 % | — |
| Reversión | 51,8 % | — |

**Conclusión: NO SUPERA.** Un AUC de 0,51 equivale a tirar una moneda: con estas variables el precio de media sesión no anticipa el cierre. No se lleva a producción.

Única señal llamativa: a las 15:30 la *reversión* acierta 59,2 % (54,6–63,6 %). Es una celda entre 30 (6 cortes × 5 modelos), así que puede ser azar por comparaciones múltiples; queda anotada para revisar con más datos, no como regla.

Reproducir: `uv run python -m apertura.modelo.intradia backtest --datos <carpeta con voo_1h.csv, es_1h.csv, vix_1h.csv, voo_1d.csv> --salida reporte.md`.

## Limitaciones

- ES usa SPY como proxy histórico (ADR-011), no precios ES exactos de 09:30/16:00.
- El tramo premarket solo puede cubrir aproximadamente dos años desde el histórico horario disponible.
- Noticias y calendario económico no entran: no tienen historia suficiente para un backtest comparable.
- FRED se retrasa dos días hábiles de forma conservadora, aunque algunas publicaciones reales llegan antes.
- `es_overnight` usa el precio de apertura de la barra horaria de las 08:00 ET (conocido a las 08:00) frente al de las 16:00 ET del día de mercado anterior.

Generado automáticamente en 117.59 s por `apertura.modelo.reporte`.
