# Apertura — instrucciones para Claude

- Responder siempre en español.
- Leer `docs/requerimientos.md` y `docs/arquitectura.md` antes de proponer cambios.
- Monorepo: `pipeline/` (Python), `app/` (React + Vite + Capacitor), `supabase/migrations/`, `docs/`.
- Una tarea por rama; nunca commits directos en `main`.
- Modelo: las features solo pueden usar datos disponibles ANTES de la hora de la predicción (evitar *look-ahead*).
  Todo cambio del modelo se valida con el backtest *walk-forward* y se compara con las líneas base.
- Secretos solo en `.env` (ignorado) y GitHub Secrets. Presupuesto de infraestructura: $0.
- Decisiones nuevas de arquitectura → añadir fila a la tabla ADR de `docs/arquitectura.md`.
- Lo pendiente → issue de GitHub (mientras no exista el repo: `docs/pendientes.md`).
