# Apertura — Modelo predictivo del VOO

Predice cada día de mercado si el ETF **VOO** (S&P 500) abrirá **al alza o a la baja**, a partir de noticias
financieras y políticas de EE. UU., mercados globales, bonos y subastas del Tesoro. Da una probabilidad,
la explica en español, mide su acierto real y simula operaciones con dinero ficticio.

> ⚠️ Proyecto personal y educativo. **No es asesoría financiera.**

## Estado

Fase 0 — Diseño. Todavía no hay código.

## Documentación

- [Requerimientos](docs/requerimientos.md)
- [Modelo de datos](docs/modelo-datos.md) · [DBML](docs/modelo-datos.dbml)
- [Arquitectura y decisiones](docs/arquitectura.md)
- Tareas: issues y tablero "Apertura" en GitHub Projects

## Stack

Python (pipeline y modelo) · GitHub Actions (tareas programadas) · Supabase (Postgres + Auth) ·
React + Vite (PWA) · Capacitor (Android).
