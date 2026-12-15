---
tags: [diseño, requerimientos]
estado: aprobado
fecha: 2026-12-14
---

# Requerimientos — Apertura (predicción de apertura: VOO y futuros del S&P 500)

> Volver a [[Inicio]] · Sigue: [[modelo-datos]] → [[arquitectura]] → [[wireframes]]

## 1. Problema

Cada día de mercado queremos saber, **antes de la apertura de Wall Street (9:30 a. m. hora de Nueva York)**,
cómo abrirán dos activos ligados al S&P 500: el ETF **VOO** (Vanguard S&P 500) y los **futuros ES** (futuros del S&P 500):
**al alza o a la baja** respecto al cierre anterior, y **en qué rango de %**.
Hoy eso exige leer a mano noticias financieras y políticas de EE. UU., mirar los mercados de Asia y Europa,
los futuros del S&P 500, los bonos del Tesoro y el calendario de datos económicos. Apertura lo automatiza,
da una probabilidad, explica el porqué y lleva la cuenta honesta de cuánto acierta.

### Expectativa realista

Predecir la dirección de la apertura es difícil. Un buen modelo acierta en torno al **52–58 %**.
Por eso el sistema **siempre** se compara contra líneas base simples (ver §6) y muestra su
tasa de acierto real, sin maquillar.

## 2. Usuarios

| Usuario | Qué hace |
|---|---|
| **Administrador** (el dueño) | Invita miembros, ve la salud del sistema, ve versiones del modelo. |
| **Miembro** (por invitación; V1: 1 miembro) | Recibe la predicción, ve historial, explicación, calendario y su cartera simulada. |

Sin inicio de sesión: la app abre directo y los datos son de solo lectura para cualquiera con el enlace (ADR-020).

## 3. Alcance de la V1 (MVP)

### 3.1 Recolección de datos (todo gratis)

| Bloque | Qué se recoge | Fuente gratuita propuesta |
|---|---|---|
| Noticias financieras y políticas de EE. UU. | Titulares y resumen: Fed, Tesoro, Casa Blanca, Congreso, macro, grandes empresas | RSS (Fed, Casa Blanca, CNBC, MarketWatch, Yahoo Finance); ver ADR-016 |
| Mercados globales | Futuros S&P 500 / Nasdaq, Asia (Nikkei, Hang Seng), Europa (Euro Stoxx 50, DAX), VIX, dólar (DXY), petróleo, oro | yfinance (con Stooq como respaldo) |
| Bonos y deuda de EE. UU. | Rendimientos 2 y 10 años, curva 10a–2a, spreads de crédito, balance de la Fed (compra/venta de deuda: QE/QT) | FRED API |
| Subastas del Tesoro | Resultado de subastas: monto, tasa, *bid-to-cover* (demanda), % de compradores extranjeros | Treasury Fiscal Data API |
| Calendario económico | FOMC, inflación (CPI/PCE), empleo (NFP), PIB, subastas | FRED Releases API + calendario FOMC de la Fed |

### 3.2 Predicción

- **Dos predicciones por día de mercado:**
  1. **Nocturna** (~16:30 ET, tras el cierre): con los datos del día. Es la que usa el *paper trading*.
  2. **Premarket** (~9:15 ET, ADR-027): actualiza con Asia, Europa, futuros nocturnos y datos de las 8:30 ET.
- **Dos activos objetivo**, cada uno con su predicción:

  | Activo | Qué se predice |
  |---|---|
  | **VOO** | Apertura 9:30 ET vs. cierre 16:00 ET del día anterior. |
  | **Futuros ES** | Precio del ES a las 9:30 ET vs. su precio a las 16:00 ET del día anterior (el ES cotiza casi 24 h, por eso se fija la hora). |

- Salida por activo:
  - **probabilidad de alza** (0–100 %), dirección (alza / baja / **neutral** si la probabilidad está entre 45 % y 55 %) y confianza;
  - **rango esperado** de la variación de apertura (ej. "+0,1 % a +0,5 %"): el rango donde debería caer la apertura **8 de cada 10 días**,
    y su valor central.
- Se registra el **resultado real** de cada activo cada día a las ~9:35 ET, y si cayó dentro del rango.

### 3.3 Funciones de la app (Android + PWA en iOS)

1. **Hoy:** predicción, probabilidad, confianza y resumen del mercado global.
2. **Explicación con IA:** qué factores pesaron (noticias, bonos, futuros…) en 3–5 frases en español.
3. **Historial y % de acierto:** predicciones pasadas, acierto diario, acierto acumulado (7 d, 30 d, total)
   y comparación con las líneas base.
4. **Calendario económico:** eventos del día y la semana con su importancia.
5. **Paper trading (simulación):** cartera ficticia por usuario y activo; curva de ganancias vs. "comprar y mantener".
   VOO: compra al cierre (16:00 ET) y venta en la apertura. ES: entrada a las 16:30 ET (el ES sigue cotizando) y salida a las 9:30 ET.
6. **Notificaciones push:** predicción premarket, resultado de la apertura y alerta si se cae el sistema (admin).

### 3.4 Funciones añadidas para que el proyecto sea sostenible

| Función | Por qué es necesaria |
|---|---|
| Backtest *walk-forward* (probar el modelo sobre años pasados avanzando en el tiempo, sin mirar el futuro) | Única forma honesta de saber si el modelo sirve. |
| Líneas base visibles | Si el modelo no le gana a "seguir los futuros", hay que saberlo. |
| Estado **neutral / no operar** | Evita señales cuando el modelo no sabe. |
| Reentrenamiento semanal con promoción controlada | El nuevo modelo solo reemplaza al actual si es mejor en el backtest. |
| Versionado de modelos | Cada predicción guarda qué versión del modelo la hizo. |
| Monitoreo del *pipeline* (la cadena de tareas automáticas) | Si una fuente falla o un job no corre, el admin se entera. |
| Calendario bursátil | No predecir en feriados ni fines de semana; manejar días de cierre anticipado. |
| Aviso legal | "No es asesoría financiera", visible en la app. |
| Modo sin conexión (PWA) | La última predicción se ve aunque no haya internet. |

## 4. Fuera de alcance (V1)

- Operar con dinero real o conectar con un broker.
- Otros activos distintos del VOO y los futuros ES; el **índice SPX** se descarta porque su valor de apertura es poco fiable
  (a las 9:30 muchas de sus acciones aún no han negociado).
- Predicción intradía o del cierre.
- Canales distintos de la app (Telegram, correo, WhatsApp).
- App nativa para iOS en App Store (iOS usa la PWA).
- Pagos, suscripciones, registro público.
- Fuentes de datos de pago.

## 5. Cuándo está terminada la V1

- [ ] El pipeline corre solo **20 días de mercado seguidos** con como máximo 1 fallo, y el fallo se notificó.
- [ ] Backtest *walk-forward* de al menos **3 años** publicado en `docs/backtest.md` con acierto, AUC y
      comparación con las líneas base.
- [ ] La PWA se instala en un iPhone (iOS 16.4 o superior) y recibe push.
- [ ] El APK de Android se instala y recibe push.
- [ ] Al menos 3 usuarios invitados entran y ven su cartera simulada.
- [ ] Cada predicción (VOO y ES) muestra explicación y rango, y queda registrada con su resultado real.
- [ ] Costo mensual de infraestructura: **$0**.

Meta de calidad (se mide, pero no bloquea la V1): acierto > 55 % en el backtest, ganarle a la línea base de futuros
y que el valor real caiga dentro del rango ~80 % de los días (si cae mucho menos o mucho más, el rango está mal calibrado).

## 6. Líneas base

| Línea base | Regla |
|---|---|
| Siempre alza | Predice "alza" todos los días. |
| Futuros | Predice la dirección del futuro del S&P 500 (ES) entre el cierre y las 9:00 ET. |
| Ayer | Repite la dirección del día anterior. |

## 7. Decisiones tomadas (antes preguntas abiertas)

| Pregunta | Decisión |
|---|---|
| Nombre de la app | **Apertura**: dice exactamente lo que predice (la apertura del mercado). |
| Tamaño del grupo | **2 personas** por ahora (1 admin + 1 miembro). Muy por debajo de todos los límites gratuitos. |
| Hora de las notificaciones | Ver tabla abajo. |
| Gemini API (plan gratis) para la explicación | **Aceptado.** Solo se envían noticias públicas y cifras de mercado. |
| Repositorio de GitHub | **Privado.** |
| Cliente | Su hermano: uso privado, sin cobro. Los planes gratuitos (incluido Vercel Hobby, no comercial) sirven. |
| "S&P 500" del cliente | Se predicen **VOO + futuros ES**; el índice SPX queda fuera (ver §4). |
| Magnitud | **Dirección + rango %** (rango del 80 %). |
| Canal | **Solo la app** (push). |

### Notificaciones

| Aviso | Hora Nueva York (ET) | Hora Lima (nov–mar) | Hora Lima (mar–nov) | Por defecto |
|---|---|---|---|---|
| Predicción premarket | 8:50 | 8:50 | 7:50 | Activado |
| Resultado de la apertura | 9:40 | 9:40 | 8:40 | Activado |
| Predicción nocturna | 16:45 | 16:45 | 15:45 | Desactivado |
| Fallo del sistema | al ocurrir | al ocurrir | al ocurrir | Solo admin |

Por qué así: 8:50 ET ya incluye los datos económicos que salen a las 8:30 ET (inflación, empleo) y deja
40 minutos antes de la apertura para decidir. La nocturna viene desactivada para no recibir dos avisos
por día; cada usuario puede activarla en Ajustes.
