---
tags: [operacion, pipeline]
estado: en-progreso
fecha: 2026-12-14
---

# Operación diaria del pipeline

> Cómo corre Apertura cada día de mercado sin que nadie lo toque. Decisión: [[decisiones#ADR-018: Jobs diarios en GitHub Actions con doble cron y ventana en hora de Nueva York|ADR-018]].
> Volver a [[Inicio]].

## Horario (hora de Nueva York, ET)

| Workflow | Cuándo | Qué hace |
|---|---|---|
| `manana.yml` | 09:15 ET, días de mercado | Descarga futuros ES por hora (usa el precio de las 09:00 ET, ADR-027), mercados de Asia y Europa de hoy y noticias → guarda la **predicción premarket** de hoy (VOO y ES). |
| `noche.yml` | 16:33 ET, días de mercado | Descarga los cierres del día, dividendos, bonos, subastas y calendario → calcula el **resultado** de hoy (¿acertó?) → cierra y registra el **paper trading** de hoy → guarda la **predicción nocturna** del siguiente día de mercado. |
| `reentrenamiento.yml` | Domingo, 07:17 ET en invierno / 08:17 ET en verano | Vuelve a correr el backtest y la selección; guarda el acierto actualizado y abre un issue si un modelo supera la línea base con IC 95 %. |
| `noticias.yml` | Cada 30 min (minutos :07 y :37), aprox. 06:00–21:00 ET de lunes a viernes | Descarga RSS, analiza titulares pendientes con Gemini (o reglas gratuitas) y avisa las noticias de importancia 3. |
| `alertas.yml` | Cada 10 min, 09:30–15:59 ET en días de mercado | Consulta el último precio de VOO, guarda su captura de un minuto y revisa las alertas personales de precio. |

En hora de Lima (UTC−5 todo el año): la mañana corre a las 09:15 en invierno de EE. UU. y a las 08:15 en verano.

Los horarios evitan a propósito los minutos :00, :30 y :45: GitHub retrasa o descarta los crons en esos minutos,
que son los más cargados. Aun así GitHub no garantiza la hora exacta (puede demorarse varios minutos); la ventana
de la mañana acepta hasta las 9:29 ET.

**Quién los lanza (ADR-025):** el reloj de Supabase (`pg_cron`) llama a la API de GitHub a cada hora indicada. Para
ver si el reloj disparó: `select jobname, status, start_time from cron.job_run_details d join cron.job j using (jobid)
order by start_time desc limit 10;` y la respuesta de GitHub en `net._http_response` (`status_code` 204 = lanzado).
**Renovar el token** (vence al año): crear uno nuevo con *Actions: Read and write* solo en este repo y ejecutar
`select vault.update_secret((select id from vault.secrets where name = 'github_reloj_token'), '<token nuevo>');`.

Cada tarea tiene dos horarios en UTC (uno para el horario de invierno y otro para el de verano). El primer paso,
`uv run python -m apertura.produccion ventana manana|noche`, decide cuál de los dos hace el trabajo. Ver [[glosario]]: *cron*,
*workflow*, *calendario bursátil*.

El reentrenamiento usa un cron semanal fijo (domingo 12:00 UTC). Para ver su informe: **Actions** → corrida de
**Reentrenamiento semanal** → **Artifacts** → `informe-backtest`.

## Requisito: secreto `DATABASE_URL`

Los workflows leen la base de datos con el secreto `DATABASE_URL` del repositorio (GitHub → Settings → Secrets and variables →
Actions). **Mientras no exista, los workflows terminan en verde con un aviso y no hacen nada.** Se crea al terminar
[[configuracion-cuentas]] (issue #3).

## Lanzarlo a mano

- En GitHub: pestaña **Actions** → "Predicción nocturna" o "Predicción premarket" → **Run workflow**. Opciones:
  - `forzar`: ejecuta aunque no sea la hora y sobrescribe la predicción del día.
  - `provocar_fallo`: falla a propósito para probar el aviso.
- En local (desde `pipeline/`, con `DATABASE_URL` en el entorno):

```bash
uv run python -m apertura.produccion ventana noche        # ¿toca ahora? imprime si/no
uv run python -m apertura.produccion manana --forzar      # premarket de hoy
uv run python -m apertura.produccion noche --forzar       # resultado de hoy + nocturna de mañana
uv run python -m apertura.produccion predecir --momento premarket --fecha 2026-12-15
uv run python -m apertura.produccion resultado --fecha 2026-12-14
uv run python -m apertura.produccion simular --fecha 2026-12-14
uv run python -m apertura.noticias_job                   # ingesta, análisis y avisos de noticias
```

## Job de noticias

`noticias.yml` usa dos franjas cron UTC para cubrir aproximadamente 06:00–21:00 ET, de lunes a viernes. Cada corrida
guarda noticias RSS nuevas, analiza las pendientes de las últimas 48 horas en lotes de hasta 20 y envía como máximo
tres alertas de importancia 3 publicadas en las tres horas previas. Se puede forzar desde **Actions → Noticias frecuentes
→ Run workflow** o localmente con `uv run python -m apertura.noticias_job`.

Para el análisis con Gemini, configura el secreto `GEMINI_API_KEY` y, opcionalmente, las variables de repositorio
`GEMINI_MODELO` y `GEMINI_MODELO_RESPALDO`. La primera selecciona el modelo principal y la segunda el de respaldo; si
no se definen, se usan `gemini-flash-latest` y `gemini-flash-lite-latest`, respectivamente. Ante un 429, un error 5xx o
un timeout, el job prueba una vez el modelo de respaldo; si ambos fallan, espera 10 s y reintenta el principal, y solo
entonces continúa con las reglas gratuitas.

## Alertas de precio

El reloj de Supabase programa `alertas.yml` con `*/10 13-21 * * 1-5` UTC (ADR-029). El trabajo vuelve a comprobar el
calendario NYSE y solo actúa entre las 09:30 (inclusive) y las 16:00 (exclusiva) de Nueva York, para cubrir el cambio de
horario de verano. Lee el último `Close` de un minuto de VOO y lo guarda en `precio_puntual` con la hora de esa barra,
no con la hora de ejecución. La tarjeta **En vivo** de Hoy lee esa captura; si el guardado falla, las alertas continúan.
Las alertas de precio bajo/alto se desactivan tras enviarse;
las de compra y movimiento pueden avisar como máximo una vez por día de Nueva York. Se requiere `DATABASE_URL` y las mismas
claves `VAPID_PRIVATE_KEY`/`VAPID_SUBJECT` de los demás avisos.

En local, desde `pipeline/`:

```bash
uv run python -m apertura.alertas revisar
uv run python -m apertura.alertas revisar --ahora 2026-12-15T15:00:00Z --forzar
```

**Configurado (15-dic-2026):** `GEMINI_MODELO=gemini-3.1-flash-lite` y `GEMINI_MODELO_RESPALDO=gemini-3.5-flash-lite`.
Se eligieron con una prueba real (5 titulares, 3 rondas, 11 modelos): 3.1-flash-lite respondió 3/3 (~8 s),
3.5-flash-lite 2/3; los alias `-latest` y los modelos más nuevos daban 503 (saturados) o no respondían. Si vuelven
a saturarse, repetir la prueba y cambiar las variables en GitHub → Settings → Variables (sin tocar código).

## Si algo falla

1. GitHub abre un issue con la etiqueta `fallo-pipeline` (o comenta el que ya está abierto) con el enlace a la corrida.
2. La tabla `ejecucion_pipeline` guarda `estado = 'error'` y el mensaje; la app lo muestra en **Ajustes → Estado del pipeline**.
3. Corregir, relanzar con **Run workflow** y `forzar`, y cerrar el issue.

## Qué se guarda

- `modelo`: una fila por regla, momento y serie (p. ej. `premarket-futuros-cqr-v1-VOO`) con su acierto en el [[backtest]].
- `prediccion`: dirección, probabilidad histórica, rango del 80 % (en **porcentaje**) y una explicación con plantilla
  (la explicación con Gemini llega en el issue #9).
- `resultado`: apertura real, variación en %, dirección real y si cayó dentro del rango.
- Si faltan los datos del día (la barra de ES de las 09:00 ET o el cierre de VOO del último día de mercado), la predicción
  **falla a propósito** en vez de usar un dato viejo.
- Los futuros ES se evalúan con el SPY como sustituto, igual que en el backtest (el SPY sigue al S&P 500 y tiene apertura a las 09:30).

## Paper trading

En la noche de cada día de mercado, después de recalcular el resultado, se registra la operación cuya fecha objetivo
es ese día. Si la predicción nocturna tiene `prob_alza > umbral_prob` de la cartera, se compra al cierre del día de
mercado anterior y se vende en la apertura; si no, queda como `sin_operar`. VOO usa sus precios diarios y ES usa SPY
como proxy. El capital se reinvierte: `cantidad = (capital inicial + ganancias anteriores) / precio de entrada` y
`ganancia = cantidad × (precio de salida + dividendo − precio de entrada) − comisión`; por ahora la comisión es cero.

Según [[decisiones#ADR-017: La app usa las líneas base mientras el modelo no las supere|ADR-017]], la nocturna actual
es una señal honesta de «sin señal» con probabilidad histórica cercana a 0,57. Como 0,57 supera el umbral 0,55, esta
regla equivale hoy a «siempre alza» y compra todas las noches.

## Rango premarket: mismas filas que el backtest

El rango premarket se entrena solo con los días que tienen dato de futuros ES (desde 2024-07), con la misma función
`filas_entrenables` que usa el [[backtest]]. Así la producción aplica exactamente el método validado (issue #25).
Validación walk-forward (488 días desde 2025): cobertura 78,7 % (VOO) y 78,3 % (ES), ancho medio 0,89 %, y el centro del
rango contradice a los futuros solo el 9,4 % de los días (la apertura real los contradice el 14,6 %).
