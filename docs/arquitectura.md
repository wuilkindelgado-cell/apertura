---
tags: [diseño, arquitectura]
estado: para revisar
fecha: 2026-12-14
---

# Arquitectura — Apertura

> Volver a [[Inicio]] · Basada en [[requerimientos]] y [[modelo-datos]] · El porqué de cada pieza: [[decisiones]]

## 1. Vista general

Tres piezas, sin servidor propio que mantener:

1. **Pipeline de datos y modelo (Python)** — corre programado en **GitHub Actions** (tareas automáticas
   que GitHub ejecuta con un horario tipo *cron*). Recoge datos, predice, explica, guarda y envía push.
2. **Supabase** — base de datos **PostgreSQL**, y API automática.
   La app lee directamente de aquí sin iniciar sesión; las reglas RLS dejan leer solo los datos públicos (ADR-020).
3. **App (React + TypeScript)** — una sola base de código:
   - **PWA** (web instalable) en Vercel → iPhone (Safari, "Añadir a pantalla de inicio") y cualquier navegador.
   - **Android**: la misma web empaquetada con **Capacitor** como APK.

```mermaid
flowchart LR
    subgraph Fuentes["Fuentes gratuitas"]
        RSS["RSS noticias<br/>Fed, Casa Blanca, CNBC,<br/>MarketWatch, Yahoo"]
        YF["yfinance / Stooq<br/>futuros, índices, VIX, DXY"]
        FRED["FRED API<br/>bonos, curva, balance Fed"]
        TES["Treasury Fiscal Data<br/>subastas de deuda"]
        CAL["FRED Releases + FOMC<br/>calendario"]
    end

    subgraph GHA["GitHub Actions (cron, Python 3.12)"]
        ING["1. Ingesta"]
        NLP["2. NLP noticias<br/>FinBERT (sentimiento)"]
        FEAT["3. Features"]
        PRED["4. Predicción<br/>LightGBM + calibración"]
        EXP["5. Explicación<br/>SHAP + Gemini (gratis)"]
        PUSH["6. Envío push"]
        RES["Resultado 9:35 ET<br/>+ paper trading"]
        TRAIN["Reentreno semanal<br/>+ backtest walk-forward"]
    end

    subgraph SB["Supabase (plan gratis)"]
        PG[("PostgreSQL<br/>+ RLS")]
        AUTH["Auth<br/>(sin uso en la app, ADR-020)"]
        STO["Storage<br/>archivos del modelo"]
    end

    subgraph Clientes
        PWA["PWA React<br/>iPhone / navegador"]
        AND["App Android<br/>Capacitor"]
    end

    Fuentes --> ING --> NLP --> FEAT --> PRED --> EXP --> PG
    EXP --> PUSH
    RES --> PG
    TRAIN --> STO
    STO --> PRED
    PG <--> PWA
    PG <--> AND
    AUTH --> PWA
    AUTH --> AND
    PUSH -- "Web Push (VAPID)" --> PWA
    PUSH -- "FCM" --> AND
    PWA -. "hosting" .- VERCEL["Vercel"]
```

## 2. Horario diario (hora de Nueva York, ET)

| Hora ET | Tarea | Qué hace |
|---|---|---|
| 16:30 | `nocturna` | Ingesta del día → predicción nocturna → cartera simulada decide si "compra al cierre" → push 16:45 (opcional). |
| 09:15 | `premarket` | Asia, Europa, futuros ES hasta las 9:00 (incluye datos de las 8:30) → predicción premarket → **push ~9:20** (ADR-027). |
| 09:35 | `resultado` | Apertura real del VOO → acierto, cierre de operaciones simuladas → **push 9:40** del resultado. |
| Dom 12:00 | `entrenamiento` | Reentrena, hace backtest *walk-forward*, promueve el modelo solo si es mejor. |

- El *cron* de GitHub usa **UTC** y puede atrasarse varios minutos. Se programa en UTC para invierno y verano,
  y el código decide si le toca correr según la hora ET real y el **calendario bursátil**
  (`pandas_market_calendars`: feriados y cierres anticipados).
- Si un job falla: queda en `ejecucion_pipeline`, GitHub avisa por correo y se envía push al admin.

## 3. El modelo

- **Un modelo por activo** (VOO y ES), cada uno con dos partes que se versionan juntas:
  - **Clasificador:** `1` si `apertura(t) > cierre(t-1)`, si no `0` → probabilidad de alza.
  - **Regresión cuantílica:** predice los percentiles 10, 50 y 90 de la variación % de apertura → rango del 80 % y valor central.
- **Dato histórico del ES:** el precio del ES exactamente a las 9:30 y 16:00 ET no existe gratis con años de historia
  (yfinance solo guarda unas semanas de datos minuto a minuto). Para el backtest se usa como aproximación la variación
  cierre→apertura del SPY, que se mueve casi igual; desde el día 1 el pipeline guarda sus propias capturas del ES
  (tabla `precio_puntual`) y, al juntar meses de datos reales, el modelo del ES se reentrena con ellas.
- **Features** (variables de entrada), calculadas solo con datos disponibles **antes** de la hora de predicción
  (si no, el backtest mentiría):
  - Mercado: retorno y volatilidad recientes del VOO, VIX, futuros ES/NQ (variación nocturna), Asia, Europa, DXY, petróleo, oro.
  - Bonos: rendimientos 2a/10a y su variación, curva 10a–2a, spread high yield, cambios en el balance de la Fed.
  - Subastas: *bid-to-cover* y % de indirectos de la última subasta vs. su promedio.
  - Noticias: sentimiento medio y volumen por categoría (fed, política, macro…) en las últimas 24 h.
  - Calendario: ¿hay FOMC, CPI o empleo hoy?, día de la semana.
- **Algoritmo:** regresión logística (línea base interpretable) y **LightGBM** (árboles de decisión potenciados),
  con probabilidades **calibradas** (que un 60 % signifique de verdad 60 %); para el rango, LightGBM con pérdida cuantílica.
- **Validación:** *walk-forward* — entrenar con años 1..N, probar con el año N+1, avanzar y repetir.
- **Explicación:** **SHAP** (calcula cuánto empujó cada feature la predicción) → los 5 factores principales
  y las noticias más relevantes se pasan a **Gemini API (plan gratuito)**, que redacta 3–5 frases en español.
  Si se agota la cuota, se usa una plantilla de texto con los mismos factores.

## 4. Stack

| Capa | Tecnología |
|---|---|
| Pipeline y modelo | Python 3.12 · pandas · scikit-learn · LightGBM · SHAP · FinBERT |
| Ejecución programada | GitHub Actions (cron) |
| Datos y login | Supabase: PostgreSQL + Auth + Storage |
| App | React + Vite + TypeScript + Tailwind + shadcn/ui · Recharts |
| Móvil | PWA (iOS) · Capacitor (Android) · Web Push + FCM |
| Explicación IA | Gemini API (plan gratis) + plantilla de respaldo |

El porqué de cada elección y lo que se descartó está en [[decisiones]] (ADR-001 a ADR-017).

## 5. Estructura del repositorio (prevista)

```
Apertura/
├── docs/                  # requerimientos, arquitectura, modelo de datos, wireframes, backtest
├── supabase/
│   └── migrations/        # SQL versionado: tablas, vistas, políticas RLS
├── pipeline/              # Python
│   ├── apertura/
│   │   ├── fuentes/       # un módulo por fuente (rss, fred, tesoro, yfinance, gdelt)
│   │   ├── nlp/           # FinBERT, categorías
│   │   ├── features/
│   │   ├── modelo/        # entrenamiento, backtest, predicción, SHAP
│   │   ├── explicacion/   # Gemini + plantilla de respaldo
│   │   ├── simulacion/    # paper trading
│   │   └── push/
│   ├── tests/
│   └── pyproject.toml
├── app/                   # React + Vite (PWA) + Capacitor (android/)
└── .github/workflows/     # ci.yml, nocturna.yml, premarket.yml, resultado.yml, entrenamiento.yml
```

## 6. Seguridad y secretos

- Claves (Supabase *secret key* `sb_secret_`, FRED, Gemini, VAPID, Firebase) solo en **GitHub Secrets** y `.env` local
  (ignorado por git). La app usa únicamente la *publishable key* pública de Supabase (`sb_publishable_`), limitada por RLS.
  Las claves antiguas `anon`/`service_role` no se usan: Supabase las retira a principios de 2027.
- Registro público desactivado en Supabase Auth; el admin invita por correo.
- Aviso legal visible: la app no es asesoría financiera.

## 7. Límites del plan gratuito (verificar al implementar)

| Servicio | Límite relevante | Riesgo |
|---|---|---|
| Supabase Free | 500 MB de base de datos; pausa el proyecto tras 7 días sin actividad | Bajo: los jobs diarios lo mantienen activo; guardar solo titulares y resúmenes. |
| GitHub Actions | 2 000 min/mes en repos privados | Bajo: ~3 jobs × ~5 min × 22 días ≈ 330 min + entrenamiento. |
| yfinance | No es una API oficial; puede romperse | Medio: reintentos y alerta si falla (Stooq se descartó, ADR-014). |
| Gemini Free | Cuota diaria limitada | Bajo: 2 llamadas/día y plantilla de respaldo. |
| Vercel Hobby | Solo uso no comercial | Correcto mientras sea un grupo privado. |

## 8. Fases

1. **Fase 0 — Diseño** (este documento): requerimientos, modelo de datos, arquitectura, wireframes, tablero.
2. **Fase 1 — Datos:** migraciones de Supabase + ingesta de todas las fuentes + histórico de 5+ años.
3. **Fase 2 — Modelo:** features, líneas base, backtest *walk-forward* → `docs/backtest.md`.
4. **Fase 3 — Pipeline diario:** jobs programados, resultado, paper trading, monitoreo.
5. **Fase 4 — App:** PWA (Hoy, Explicación, Historial, Calendario, Simulación) + push (sin login, ADR-020).
6. **Fase 5 — Android:** Capacitor + FCM; despliegue de prueba (*staging*) y feedback del grupo.

El despliegue a *staging* empieza en la fase 3, para que el grupo pruebe con datos reales lo antes posible.
