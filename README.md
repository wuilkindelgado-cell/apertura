# Apertura — Modelo predictivo del VOO

Predice cada día de mercado si el ETF **VOO** y los **futuros ES** del S&P 500 abrirán **al alza o a la baja**, y en qué rango, a partir de noticias
financieras y políticas de EE. UU., mercados globales, bonos y subastas del Tesoro. Da una probabilidad,
la explica en español, mide su acierto real y simula operaciones con dinero ficticio.

> ⚠️ Proyecto personal y educativo. **No es asesoría financiera.**

## Estado

Fase 0 — Diseño. Todavía no hay código.

## Documentación

- Bóveda de Obsidian: abrir la carpeta `docs/` como bóveda y empezar por `Inicio.md`
- [Requerimientos](docs/requerimientos.md)
- [Modelo de datos](docs/modelo-datos.md) · [DBML](docs/modelo-datos.dbml)
- [Arquitectura](docs/arquitectura.md) · [Decisiones (ADR)](docs/decisiones.md) · [Wireframes](docs/wireframes.md) · [Glosario](docs/glosario.md)
- Tareas: issues y tablero "Apertura" en GitHub Projects

## Stack

Python (pipeline y modelo) · GitHub Actions (tareas programadas) · Supabase (Postgres + Auth) ·
React + Vite (PWA) · Capacitor (Android).
