---
tags: [indice]
---

# 📈 Apertura: Inicio

> Mapa del proyecto. En Obsidian, **Ctrl+G** abre el grafo de conexiones.
> Apertura predice cada día de mercado si el **VOO** y los **futuros ES** (S&P 500) abrirán al alza o a la baja, y en qué rango.

## Método (en orden)

1. ✅ [[requerimientos]]: qué hace la V1 y cuándo está terminada
2. ✅ [[modelo-datos]]: tablas y relaciones (fuente: `modelo-datos.dbml`)
3. ✅ [[arquitectura]]: piezas del sistema y horario diario
   - [[decisiones]]: por qué cada tecnología (ADR-001 a ADR-019)
4. ✅ [[wireframes]]: bocetos de las 7 pantallas (Excalidraw)
5. 🟡 Fase 1 — Datos
   - 🟡 [[configuracion-cuentas]]: crear cuentas y claves (issue #3)
   - ✅ Migraciones de Supabase + pruebas RLS (issue #4) → `supabase/`
6. 🟡 Fase 2 — Modelo
   - ✅ [[backtest]]: resultados honestos del walk-forward (issue #8)
   - ✅ Rango calibrado (CQR) y selección para producción (issue #20, ADR-017)
7. 🟡 Fase 3 — Producción
   - 🟡 [[operacion]]: jobs diarios en GitHub Actions (issue #10)
8. 🟡 Fase 4 — App: PWA con 6 pantallas y modo demo (issue #12, falta Web Push)
9. 🟡 Fase 5 — [[android]]: APK con Capacitor (falta push con FCM, issue #13)

## Referencia

- [[glosario]]: términos técnicos explicados

## Enlaces

- Repo (privado): https://github.com/wuilkindelgado-cell/apertura
- Tablero: GitHub Projects → "Apertura"
