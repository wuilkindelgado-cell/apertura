# Oráculo Bursátil (antes "Apertura") — Modelo predictivo del VOO

Predice cada día de mercado si el ETF **VOO** y los **futuros ES** del S&P 500 abrirán **al alza o a la baja**, y en qué rango, a partir de noticias
financieras y políticas de EE. UU., mercados globales, bonos y subastas del Tesoro. Da una probabilidad,
la explica en español, mide su acierto real y simula operaciones con dinero ficticio.

> ⚠️ Proyecto personal y educativo. **No es asesoría financiera.**

## Estado

En producción: predicción diaria de cómo abre y cómo cierra VOO, web en https://apertura-five.vercel.app y app Android.

**App Android:** la última versión siempre está en
https://github.com/wuilkindelgado-cell/apertura/releases/latest/download/oraculo.apk
(al instalarla, el celular pide permitir «instalar apps desconocidas» al navegador o a WhatsApp). La compila y publica
`.github/workflows/apk.yml` en cada cambio de `app/` (ver ADR-032).

## Documentación

- Bóveda de Obsidian: abrir la carpeta `docs/` como bóveda y empezar por `Inicio.md`
- [Requerimientos](docs/requerimientos.md)
- [Modelo de datos](docs/modelo-datos.md) · [DBML](docs/modelo-datos.dbml)
- [Arquitectura](docs/arquitectura.md) · [Decisiones (ADR)](docs/decisiones.md) · [Wireframes](docs/wireframes.md) · [Glosario](docs/glosario.md)
- Tareas: issues y tablero "Apertura" en GitHub Projects

## Stack

Python (pipeline y modelo) · GitHub Actions (tareas programadas) · Supabase (Postgres + Auth) ·
React + Vite (PWA) · Capacitor (Android).

## Pipeline de datos (Python)

Requiere [uv](https://docs.astral.sh/uv/) y un `.env` en la raíz con `DATABASE_URL` (ver `.env.example`).

```bash
cd pipeline
uv sync                                                    # instala dependencias
uv run python -m apertura.ingesta todo --desde 2015-01-01  # carga histórica de mercados y bonos
uv run python -m apertura.ingesta todo                     # carga incremental (últimos días)
uv run python -m apertura.ingesta puntual --hora 09:30     # precio del ES a una hora exacta
uv run pytest                                              # pruebas (integración si TEST_DATABASE_URL apunta a un Postgres)
```

Base de datos: `bash supabase/tests/run_tests.sh` aplica las migraciones en un Postgres 16 de Docker y prueba la seguridad (RLS).
