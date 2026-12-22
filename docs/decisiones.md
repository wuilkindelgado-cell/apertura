---
tags: [diseño, adr]
estado: aprobado
fecha: 2026-12-14
---

# Decisiones (ADR)

> Volver a [[Inicio]] · Contexto: [[arquitectura]]
>
> ADR = *Architecture Decision Record*: una decisión técnica, por qué se tomó y qué se descartó.
> Una decisión nueva se añade al final con el número siguiente; una que cambia no se borra: se marca
> "Reemplazada por ADR-0xx".

## ADR-001: Python 3.12 para el pipeline (pandas, scikit-learn, LightGBM, SHAP, transformers)

- **Estado:** aceptada (2026-12-14)
- **Por qué:** Es el estándar para datos y ML; todas las librerías financieras están ahí.
- **Descartado:** Node.js (ecosistema de ML pobre).

## ADR-002: GitHub Actions como ejecutor programado

- **Estado:** aceptada (2026-12-14)
- **Por qué:** Gratis, ya usamos GitHub, logs y reintentos incluidos, nada que mantener encendido.
- **Descartado:** Railway/servidor propio (cuesta), Supabase Edge Functions (no corren Python/ML).

## ADR-003: Supabase (Postgres + Auth + Storage)

- **Estado:** aceptada (2026-12-14)
- **Por qué:** Plan gratis suficiente; login por invitación sin programarlo; RLS da seguridad sin backend propio.
- **Descartado:** Firebase (NoSQL, peor para series de tiempo y consultas SQL).

## ADR-004: Sin API backend propia en la V1: la app lee Supabase directo

- **Estado:** aceptada (2026-12-14)
- **Por qué:** Menos piezas, menos costo. Toda la lógica pesada vive en el pipeline.
- **Descartado:** FastAPI en un servidor (se añade si un día hace falta lógica en vivo).

## ADR-005: React + Vite + TypeScript + Tailwind + shadcn/ui, gráficos con **Recharts**

- **Estado:** aceptada (2026-12-14)
- **Por qué:** PWA fácil con `vite-plugin-pwa`; shadcn/ui da componentes listos; exporta estático, ideal para Capacitor.
- **Descartado:** Next.js (su servidor no aporta aquí y complica Capacitor).

## ADR-006: PWA para iOS + Capacitor para Android

- **Estado:** aceptada (2026-12-14)
- **Por qué:** Un solo código para las dos plataformas. iOS 16.4+ admite push en PWA instalada.
- **Descartado:** App nativa iOS (requiere Mac y cuenta Apple de $99/año).

## ADR-007: Web Push (VAPID) para PWA y **Firebase Cloud Messaging** para Android

- **Estado:** aceptada (2026-12-14)
- **Por qué:** Ambos gratis; el pipeline envía con `pywebpush` y `firebase-admin`.
- **Descartado:** OneSignal (otro proveedor más con datos de usuarios).

## ADR-008: FinBERT local para sentimiento

- **Estado:** aceptada (2026-12-14)
- **Por qué:** Modelo gratuito especializado en texto financiero; corre en CPU en Actions.
- **Descartado:** LLM para todo (límites de cuota del plan gratis).

## ADR-009: Gemini API, plan gratis, solo para redactar la explicación

- **Estado:** aceptada (2026-12-14)
- **Por qué:** La tarea es poca (2 llamadas al día) y el plan gratis alcanza. Hay alternativa sin IA.
- **Descartado:** API de pago (presupuesto $0).

## ADR-010: Monorepo (un solo repositorio con `pipeline/`, `app/`, `supabase/`, `docs/`)

- **Estado:** aceptada (2026-12-14)
- **Por qué:** Un proyecto, un tablero, un historial.
- **Descartado:** Repos separados (más coordinación para una sola persona).

## ADR-011: Predecir VOO + futuros ES; descartar el índice SPX

- **Estado:** aceptada (2026-12-14)
- **Por qué:** el cliente pidió "el S&P 500". El ES es lo que operan los traders y cotiza casi 24 h, así que la predicción
  nocturna se puede simular operándola a las 16:30 ET. El esquema ya soporta varios activos (`serie.es_objetivo`).
- **Descartado:** el índice SPX, porque su valor de apertura repite precios viejos de acciones que aún no negociaron.
- **Riesgo:** no hay histórico gratis del ES a hora exacta; el backtest usa el SPY como aproximación (ver [[arquitectura]] §3).

## ADR-012: Rango esperado con regresión cuantílica (LightGBM)

- **Estado:** aceptada (2026-12-14)
- **Por qué:** el cliente quiere saber también cuánto. Predecir los percentiles 10 y 90 da un rango honesto ("8 de cada 10 días")
  y se valida midiendo la cobertura real, sin suponer que los retornos tienen forma de campana.
- **Descartado:** un solo número de variación esperada (da falsa precisión); intervalos con desviación estándar (suponen una distribución normal,
  y los retornos de mercado tienen colas más gruesas).
## ADR-013: El pipeline escribe por conexión directa a Postgres (`DATABASE_URL`)

- **Estado:** aceptada (2026-12-14)
- **Por qué:** la carga histórica son decenas de miles de filas; con SQL directo (psycopg 3) se hacen *upserts* en lote
  (`INSERT ... ON CONFLICT`) en una transacción, y las mismas funciones se prueban contra un Postgres 16 local en Docker y en CI.
- **Descartado:** escribir por la API REST de Supabase con la *secret key* (más lento en lotes grandes y difícil de probar sin Supabase).
- **Cuidado:** `DATABASE_URL` da acceso total; solo en `.env` y GitHub Secrets.

## ADR-014: Fuentes de datos de mercado y bonos

- **Estado:** aceptada (2026-12-14), tras probar en vivo cada fuente.
- **Decisión:** yfinance para precios (diarios y de 1 minuto para el ES), descargando de uno en uno con reintentos;
  FRED por su CSV público sin clave.
- **Por qué:** yfinance funcionó; en paralelo falló con `database is locked` (su caché interna). El CSV de FRED respondió con
  datos desde 1962 sin necesidad de cuenta.
- **Descartado:** Stooq como respaldo (respondía 404); la clave de FRED API queda opcional.
- **Spread de crédito:** FRED solo publica ~3 años del spread *high yield* de ICE (BAMLH0A0HYM2) por licencia;
  para el backtest se añade BAA10Y (Moody's Baa − 10 años), con historia completa.
- **Riesgo:** yfinance no es oficial. Si falla tras los reintentos, el job queda en `error` en `ejecucion_pipeline` y se avisa al admin.
## ADR-015: Fuentes de subastas del Tesoro y del calendario económico

- **Estado:** aceptada (2026-12-14), tras probar cada fuente en vivo.
- **Subastas:** TreasuryDirect (`TA_WS/securities/auctioned` y `announced`) para lo reciente y lo anunciado, porque está al día;
  la API Fiscal Data (`auctions_query`) solo para el histórico, porque va ~7 semanas atrasada.
- **Calendario:** FOMC desde la página de calendarios de la Fed (HTML), BLS (inflación, empleo, PPI, JOLTS) desde su calendario ICS,
  BEA (PIB, PCE) desde su JSON de fechas, y subastas de 10 y 30 años desde TreasuryDirect.
- **Descartado:** el endpoint `upcoming_auctions` de Fiscal Data (datos de 2024); la API de fechas de FRED (pide clave).
- **Limitación:** el ICS de BLS solo trae el año en curso; las fechas del año siguiente aparecen cuando BLS las publica
  (el job diario las recoge solo).
- **Riesgo:** el HTML de la Fed puede cambiar de formato; el parseo tiene pruebas con una copia real y el job avisa si no encuentra reuniones.

## ADR-016: Noticias por RSS y sentimiento con FinBERT en CPU

- **Estado:** aceptada (2026-12-14), tras probar cada fuente en vivo.
- **Fuentes activas:** Reserva Federal, Casa Blanca, CNBC, MarketWatch y Yahoo Finance (titulares del S&P 500), todas por RSS.
- **Sentimiento:** FinBERT (`ProsusAI/finbert`) en CPU: sentimiento = p(positivo) − p(negativo), de −1 a 1. Solo se calcula para noticias nuevas.
  `torch` se instala desde el índice *solo CPU* de PyTorch (el de PyPI en Linux trae CUDA, ~2 GB) y en un grupo opcional `nlp`.
- **Descartado:** GDELT (responde 429 por su límite de 1 petición cada 5 s), los RSS de Tesoro y Yahoo antiguos (404) y Google News RSS
  (condiciones de uso poco claras para uso automatizado).
- **Riesgo:** los RSS pueden cambiar de URL; cada fuente falla por separado sin detener a las demás, y queda en la bitácora del pipeline.

## ADR-017: La app usa las líneas base mientras el modelo no las supere

- **Estado:** aceptada (2026-12-14), según el backtest real ([[backtest]]) y la regla de `apertura/modelo/seleccion.py`.
- **Actualizado por ADR-019.**
- **Resultado:** nocturna: los modelos empatan con *siempre alza* (~56 %, AUC ≈ 0,5). Premarket: el mejor modelo ("sigue a los futuros")
  empata con la línea base *futuros* (~85 %); ninguna variable predice cuándo la apertura contradice a los futuros.
- **Decisión:** la app muestra en premarket la **dirección de los futuros** (ES 08:00 vs 16:00 del día anterior) con su probabilidad
  histórica y el **rango del 80 % calibrado con CQR** (cobertura real ~79 %). La nocturna se muestra como **"sin señal"** con la
  probabilidad histórica de alza. El reentrenamiento semanal vuelve a aplicar la regla: si un modelo supera a la línea base con IC 95 %,
  pasa a producción solo.
- **Descartado:** mostrar el modelo como "IA que predice" sin ventaja demostrada (engañaría a los usuarios).
- **Siguiente:** acumular historia de noticias y calendario (features que hoy no se pueden probar) y revisar en 3–6 meses.

## ADR-018: Jobs diarios en GitHub Actions con doble cron y ventana en hora de Nueva York

- **Estado:** aceptada (2026-12-14), issue #10.
- **Problema:** el cron de GitHub Actions solo entiende UTC, y la hora de Nueva York cambia entre invierno (UTC−5) y verano (UTC−4).
  Además, GitHub puede retrasar las corridas programadas varios minutos.
- **Decisión:** cada workflow tiene **dos crons** (uno por cada horario) y el primer paso pregunta a `apertura.produccion ventana`
  si es la hora correcta en Nueva York y si hoy abre la bolsa (calendario NYSE de `pandas-market-calendars`, con feriados y cierres
  tempranos). Solo la corrida que cae en la ventana hace el trabajo; la otra termina en verde sin hacer nada.
  - Mañana: crons 12:45 y 13:45 UTC → ventana 08:30–09:29 ET.
  - Noche: crons 20:35 y 21:35 UTC → ventana 16:15–23:59 ET.
- **Idempotencia:** si la predicción ya existe, no se vuelve a escribir (salvo `--forzar`), así una corrida repetida no cambia nada.
- **Aviso de fallo:** si un paso falla, el workflow abre (o comenta) un issue con la etiqueta `fallo-pipeline`, que llega como
  notificación de GitHub. Además queda `estado = 'error'` en `ejecucion_pipeline`, que la app muestra en Ajustes.
- **Descartado:** un servidor propio con cron (cuesta dinero y hay que mantenerlo); `pg_cron` en Supabase (no puede ejecutar Python
  ni descargar datos de yfinance).

## ADR-019: Reentrenamiento semanal con promoción manual

- **Estado:** aceptada (2026-12-16), issue #24.
- **Decisión:** cada domingo el job vuelve a ejecutar el backtest *walk-forward* y la regla de selección. Guarda el resultado
  auditable en `seleccion_produccion`, y la producción usa el acierto actualizado de esa selección.
- **Promoción:** si un modelo supera a su línea base con IC 95 %, el workflow abre un issue. La promoción sigue siendo manual:
  se revisa el informe y se escribe el código del modelo en producción mediante su propio PR, porque hoy producción solo
  implementa las líneas base.
- **Por qué:** evita convertir automáticamente una señal estadística en lógica de producción sin revisión humana, manteniendo
  a la vez actualizado el acierto que la app comunica.
- **Descartado:** promover el clasificador de forma automática solo porque supera una vez el umbral estadístico.

## ADR-020: La app abre sin inicio de sesión (lectura pública)

- **Estado:** aceptada (2026-12-14). Reemplaza el login por invitación de ADR-003 y [[requerimientos]].
- **Decisión:** la app entra directo a la pantalla Hoy, sin pedir correo. El rol `anon` de Supabase (el de la clave
  publicable) puede **leer** los datos de mercado, las predicciones, los resultados, las carteras simuladas y el estado
  del pipeline (migración `20261217000000_lectura_publica.sql`). No puede escribir nada.
- **Sigue cerrado:** `perfil` (correos y roles), `suscripcion_push` y `seleccion_produccion`. Solo los escribe el pipeline.
- **Ajustes:** los interruptores de avisos se guardan en el dispositivo (`localStorage`), porque ya no hay perfil.
- **Por qué:** el servidor de correo gratuito de Supabase manda solo 2 correos por hora y no deja editar la plantilla
  (no se puede enviar el código), y el enlace no abre la app de Android. Para 2 usuarios, el login era más fricción
  que protección: los datos son predicciones de mercado, no datos personales.
- **Costo aceptado:** cualquiera que tenga el enlace de la app ve las predicciones y las carteras simuladas.
- **Descartado:** configurar SMTP propio con Gmail para mantener el login (más pasos para el usuario); dejar la sesión
  iniciada una sola vez (el usuario prefirió que no haya login).

## ADR-021: Navegación en 4 pestañas y lenguaje simple

- **Estado:** aceptada (2026-12-14).
- **Decisión:** la app pasa de 6 pestañas a 4, y cada una responde una pregunta:
  - **Hoy:** ¿cómo abrirá la bolsa? El "¿Por qué?" va plegado dentro.
  - **Resultados:** ¿le fue bien a la señal? Une Historial y Simulación.
  - **Agenda:** anuncios económicos.
  - **Ajustes:** avisos, "¿Cómo funciona?" y el estado del sistema, plegado.
- **El selector VOO / Futuros S&P** solo aparece donde cambia algo, en Hoy y Resultados.
- **Lenguaje:** en pantalla no aparecen términos técnicos (premarket, backtest, paper trading, pipeline, líneas base).
  Un mismo dato no se muestra dos veces.
- **Por qué:** el usuario veía secciones duplicadas y textos que una persona cualquiera no entiende. Apple recomienda
  como máximo 5 pestañas.
- **Bocetos:** [[wireframes]], versión 2.

## ADR-022: Noticias cada 30 min con análisis de Gemini y avisos Web Push

- **Estado:** aceptada (2026-12-18).
- **Decisión:** GitHub Actions ejecuta la ingesta de RSS cada 30 minutos durante la jornada ampliada de EE. UU. Analiza
  los titulares con Gemini cuando hay cuota disponible y usa reglas locales si falta la clave o la API falla. Solo las
  noticias de importancia 3 generan aviso Web Push, con un máximo de tres por corrida.
- **Dispositivos:** la app sin inicio de sesión registra su suscripción mediante funciones RPC `security definer`;
  la tabla no es legible ni escribible directamente por `anon` o `authenticated`.
- **Por qué:** los minutos gratuitos de Actions bastan para unas 600 corridas mensuales y evitan mantener Edge Functions.
  El respaldo por reglas conserva el coste en $0 y evita perder alertas por una cuota o un error temporal de Gemini.
- **Límite:** las noticias se muestran y avisan, pero **no** alimentan el modelo de predicción hasta validarlas con un
  backtest que no tenga *look-ahead*.

## ADR-023: Traducción gratuita de respaldo para noticias

- **Estado:** aceptada (2026-12-15).
- **Contexto:** sin una clave de Gemini las noticias quedaban en inglés, aunque las reglas locales pudieran estimar su impacto.
- **Decisión:** usar el endpoint público no oficial de Google Translate `gtx` solo para titulares públicos, sin datos personales.
  Gemini sigue siendo la opción principal para redactar y mejorar el análisis.
- **Consecuencias:** el endpoint puede dejar de funcionar sin aviso; si falla se conserva el título original y la noticia se
  reintenta en la siguiente corrida.

## ADR-024: La app se llama "Oráculo Bursátil"

- **Fecha:** 2026-12-15 · **Estado:** aceptada
- **Contexto:** "Apertura" describía la hora de la predicción, no lo que hace la app. El usuario pidió un
  nombre relacionado con el mercado y las predicciones.
- **Decisión:** nombre visible **Oráculo Bursátil**; en la pantalla de inicio y en Android, **Oráculo**
  (iOS corta los nombres largos). Ícono 3D en Blender: bola de cristal con velas de bolsa al alza
  (`app/assets/fuente/icono.py`).
- **Qué NO cambia:** el repositorio, el proyecto de Supabase, el dominio de Vercel y el `appId` de
  Android (cambiarlo instalaría una app distinta y perdería la anterior). El código interno sigue
  diciendo "apertura" donde se refiere a la apertura del mercado.

## ADR-025: El reloj de las tareas automáticas es Supabase (pg_cron), no GitHub

- **Fecha:** 2026-12-15 · **Estado:** aceptada
- **Contexto:** desde que se creó el repositorio, GitHub Actions no disparó **ningún** `schedule` (ni moviendo los
  crons a minutos poco usados). El 15 de diciembre no hubo señal de la mañana. GitHub no garantiza los crons.
- **Decisión:** `pg_cron` en Supabase lanza cada workflow a su hora llamando a la API de GitHub
  (`workflow_dispatch`) con `pg_net` (migración `20261219000000_reloj_supabase.sql`, función
  `reloj.lanzar_workflow`). El token de GitHub es *fine-grained*, solo con permiso **Actions: Read and write** sobre
  este repositorio, y se guarda en **Supabase Vault** como `github_reloj_token` (nunca en el repo). Los workflows
  quedan solo con `workflow_dispatch`, para que no corran dos veces si GitHub algún día dispara sus crons.
- **Alternativas descartadas:** seguir con crons de GitHub (no corren); cron-job.org (otra cuenta y otro servicio
  que vigilar); un temporizador en la PC del usuario (depende de que esté prendida).
- **Consecuencias:** costo $0 (pg_cron y pg_net vienen en el plan gratuito). El token vence: hay que renovarlo
  antes de su fecha y actualizar Vault (ver `docs/operacion.md`). Historial del reloj: `cron.job_run_details`;
  respuestas de GitHub: `net._http_response` (204 = lanzado).

## ADR-026: No hay predicción intradía (cómo cierra el día) mientras no supere a las bases

- **Fecha:** 2026-12-15 · **Estado:** aceptada
- **Contexto:** el usuario pidió una predicción también con la bolsa abierta: si VOO cerrará arriba o abajo del
  precio de cada hora (10:30–15:30 ET).
- **Decisión:** se construyó `apertura/modelo/intradia.py` y su backtest walk-forward con ~3 años de barras de 1 h.
  Logística y LightGBM aciertan ~51,8 % (AUC 0,51), igual que las líneas base: **no se lleva a la app**. Mostrar
  una "predicción" con acierto de moneda sería engañoso. El código queda para repetir la prueba con más datos o
  variables nuevas (ver `docs/backtest.md`, sección Intradía).
- **Alternativas descartadas:** publicarla con aviso de baja confianza (daría una falsa sensación de saber);
  usar la regla de reversión de las 15:30 (59 %, pero es 1 de 30 combinaciones probadas: probable azar).
- **Consecuencias:** la app sigue prediciendo solo la apertura. Si se reintenta, el criterio es el mismo: límite
  inferior del IC 95 % por encima de la mejor base.

## ADR-027: La señal premarket usa el precio de ES de las 09:00 ET y sale a las 09:15

- **Fecha:** 2026-12-15 · **Estado:** aceptada
- **Contexto:** el laboratorio (E3, `docs/laboratorio-reporte.md`) midió con 583 días cuánto acierta "la apertura de
  SPY va en la dirección de los futuros ES" según la hora: 04:00 77,9 %, 06:00 80,6 %, 07:00 83,2 %, 08:00 87,1 %,
  **09:00 93,5 % (IC 91,2–95,2 %)**. La señal usaba el precio de las 08:00.
- **Decisión:** `es_overnight` usa el Open de la barra horaria de las 09:00 ET (conocido a las 09:00; constante
  `HORA_ES_PREMARKET`), el corte del premarket pasa a las 09:15 y el reloj lanza `manana.yml` a las 09:15 ET
  (migración `20261220000000_premarket_9am.sql`). El aviso llega ~9:20, unos 10 minutos antes de la apertura.
- **Alternativas descartadas:** quedarse en 08:00 (6 puntos menos de acierto); 09:25 con datos de 1 minuto (Yahoo los
  da con retraso y solo 7 días de historia: no se puede validar).
- **Consecuencias:** menos tiempo entre el aviso y la apertura. La app considera la señal "pendiente" hasta las 9:30.
  El acierto mostrado se actualiza con el reentrenamiento semanal (selección con la nueva hora).

## ADR-028: Rango diario con HAR + VIX y ajustes explícitos por evento

- **Fecha:** 2026-12-21 · **Estado:** aceptada
- **Contexto:** el experimento E2 ([[laboratorio-reporte]]) obtuvo correlación fuera de muestra 0,79 durante 22 años al predecir el rango del día siguiente con HAR + VIX. Una orden límite en el cuantil 20 % de caída se llenó ~16 % de los días y compró ~1,1 % debajo de la apertura. En 2025–2026 los rangos reales aumentaron en FOMC (×1,36, n=8) y empleo (×1,16, n=22).
- **Decisión:** publicar para VOO un rango de precios y un límite orientativo de compra a partir de un HAR de la volatilidad realizada y el cierre del VIX. Los eventos FOMC, empleo y PCE de importancia 3 ajustan la volatilidad por ×1,30, ×1,15 y ×1,10 respectivamente; se conserva el evento y multiplicador en la base para auditoría.
- **Alternativas descartadas:** LightGBM para este rango (menor R² en el laboratorio); no usar multiplicadores (subestimaría sistemáticamente días de anuncios importantes).
- **Consecuencias:** el rango es una estimación de movimiento, no una recomendación ni una predicción de dirección. La última fila de features solo usa datos cerrados antes de la fecha objetivo; si falla, no bloquea la señal principal.

## ADR-029: Alertas de precio por dispositivo y revisión cada diez minutos

- **Fecha:** 2026-12-22 · **Estado:** aceptada
- **Contexto:** la app no tiene cuentas ni un servidor propio. Cada suscripción Web Push ya identifica de forma secreta a un navegador mediante su endpoint, y el rango diario publica un límite orientativo de compra.
- **Decisión:** guardar hasta diez alertas de VOO por `dispositivo_push`: precio bajo, alto, llegada al límite de compra y movimiento porcentual. La app solo usa RPC `security definer` con el endpoint actual; la tabla queda sin acceso directo para `anon` ni `authenticated`. `pg_cron` lanza `alertas.yml` cada 10 minutos entre 13:00 y 20:59 UTC de lunes a viernes; el pipeline decide con el calendario NYSE y el horario ET si la sesión está abierta. Bajo y alto se desactivan tras el primer aviso; compra y movimiento se limitan a uno por día ET.
- **Por qué:** conserva el modelo sin cuentas, evita exponer endpoints push y cuesta $0. El intervalo acota tanto el uso de Actions como el retraso del aviso sin necesitar un servidor persistente.
- **Alternativas descartadas:** sondeo desde el celular (no funciona si la app está cerrada); una Edge Function con cron (añade infraestructura); alertas repetidas cada diez minutos (ruidosas).

## ADR-030: Dos predicciones (apertura y cierre) y confianza según el tamaño del movimiento

- **Fecha:** 2026-12-19 · **Estado:** aceptada
- **Contexto:** la app solo decía cómo abre VOO y mostraba siempre ~92 % de confianza, aunque los futuros casi no se
  hubieran movido. ADR-026 descartó predecir el cierre *frente al precio del momento* (≈ azar). Aquí la pregunta es
  otra: ¿cierra por encima del cierre de **ayer**? Lo que VOO ya lleva ganado o perdido sí informa sobre eso.
- **Medición** (`python -m apertura.modelo.cierre medir`, *walk-forward* mensual, señal solo con confianza ≥ 60 %):

  | Momento | Días | Con señal | Acierto con señal (IC 95 %) | Siempre sube, mismos días |
  |---|---|---|---|---|
  | 9:00 con futuros ES | 321 | 71 % | 74,7 % (68,7–79,9) | 55,5 % |
  | Control: hueco de SPY, 2001–2026 | 6530 | 69 % | 75,0 % (73,7–76,3) | 56,0 % |
  | 10:30 | 472 | 78 % | 83,2 % (79,0–86,6) | 57,1 % |
  | 12:30 | 471 | 88 % | 88,7 % (85,3–91,4) | 56,4 % |
  | 15:30 | 468 | 92 % | 94,4 % (91,8–96,2) | 55,1 % |

  Sin señal (confianza < 60 %) el acierto a las 9:00 fue 53,3 %: una moneda. El rango del 80 % cubrió entre 81 % y 86 %.
  Apertura (321 días): con confianza < 60 % acertó 53 %; con ≥ 95 %, 98,5 %. El error de Brier baja de 0,069 a 0,061.
- **Decisión:** tabla `prediccion_cierre` (nocturna sin dirección, premarket, y sesión cada 10 minutos). Es una regresión
  logística sobre `variación actual / movimiento típico (HAR + VIX)` con coeficientes por hora en
  `modelo/cierre.json`. La apertura usa otra logística sobre el movimiento de ES. Bajo 60 % no se da dirección.
  El acierto en vivo del cierre (`v_acierto_cierre`) solo cuenta el pronóstico hecho antes de abrir.
- **Cambio de contrato:** `ES=F` salta de contrato cerca del tercer viernes de marzo, junio, septiembre y diciembre e
  inventa un ~0,9 %. En esa ventana, si ES y VOO premarket difieren más de 0,4 puntos, se usa VOO
  (`apertura/vencimiento.py`). Son pocos casos (9 días en 2,4 años): corrige un error de datos, no mejora la estadística.
- **Alternativas descartadas:** LightGBM para el cierre (ADR-026: sin ventaja y más difícil de explicar); coeficientes de
  SPY desde 2000 (exageraban la confianza al aplicarse a ES: 88 % anunciado, 83 % real).
- **Límites:** casi toda la ventaja viene del movimiento ya ocurrido, no de anticipar lo que pasa después de abrir. El
  umbral de 60 % se eligió viendo los datos de ES; el control de 26 años lo respalda. Los coeficientes no se reentrenan
  solos: hay que volver a ejecutar `medir`.

## ADR-031: Mostrar primero los últimos datos guardados y actualizar detrás

- **Fecha:** 2026-12-19 · **Estado:** aceptada
- **Contexto:** Hoy tardaba 2,8 s en PC y 10 s en un celular con 4G lento (primera visita), y cada cambio de pestaña o
  refresco de 2 minutos volvía a la pantalla de carga.
- **Decisión:** `app/src/lib/cache.ts` guarda la última respuesta de cada pantalla (memoria y `localStorage`, máximo
  24 h, separada por versión de la app). Se muestra al instante y se sustituye al llegar la nueva. Con más de 5 minutos, o si falla la
  red, se indica la hora de los datos. El gráfico de Resultados se descarga aparte, Hoy pasa de cuatro rondas de
  consultas a dos y la conexión con Supabase se abre antes.
- **Alternativas descartadas:** TanStack Query (una dependencia más para cinco pantallas); una RPC única (ahorraría una
  ronda, pero duplicaría en SQL la lógica de la app).
- **Consecuencias:** durante un instante pueden verse datos anteriores, siempre con su hora si son viejos.

## ADR-032: APK firmada con una llave fija y publicada en GitHub Releases

- **Fecha:** 2026-12-22 · **Estado:** aceptada
- **Contexto:** se quiere pasar la app Android a otras personas. La APK de prueba llevaba la firma *debug*, distinta en
  cada PC: Android rechaza instalar una versión nueva encima de otra con firma diferente, y no había un enlace de descarga.
- **Decisión:** una llave de firma propia (*keystore*) que vive fuera del repo; en CI llega como secretos
  `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD` y `ANDROID_KEY_ALIAS`. `.github/workflows/apk.yml` compila
  la APK *release* en cada cambio de `app/` en `main` y la sube a una release `app-v1.N`. El enlace
  `releases/latest/download/oraculo.apk` siempre entrega la última versión. La app consulta la API de releases y avisa si hay una más
  nueva. En la app nativa: botón atrás de Android, bienvenida de tres pasos, compartir nativo, y los avisos remiten a la web
  (Web Push no funciona dentro del WebView).
- **Alternativas descartadas:** Google Play (cuenta de pago de USD 25 y revisión); Firebase App Distribution (exige
  cuenta y correo de cada persona); avisos nativos con FCM (queda en el issue #13).
- **Consecuencias:** si se pierde la llave, nadie podrá actualizar encima y habrá que desinstalar y reinstalar. Por eso hay una
  copia en `C:\Users\nilso\.oraculo\` y conviene guardar otra fuera del PC.
