# Apertura — instrucciones para Claude

- Responder siempre en español.
- Leer `docs/requerimientos.md` y `docs/arquitectura.md` antes de proponer cambios.
- Monorepo: `pipeline/` (Python), `app/` (React + Vite + Capacitor), `supabase/migrations/`, `docs/`.
- Una tarea por rama; nunca commits directos en `main`.
- Modelo: las features solo pueden usar datos disponibles ANTES de la hora de la predicción (evitar *look-ahead*).
  Todo cambio del modelo se valida con el backtest *walk-forward* y se compara con las líneas base.
- Base de datos: migraciones SQL en `supabase/migrations/` (nunca editar una ya aplicada: crear otra). Probar con
  `bash supabase/tests/run_tests.sh` (Postgres 16 en Docker + prueba de RLS); también corre en CI en cada PR.
- Supabase: usar claves `sb_publishable_` / `sb_secret_`; las `anon`/`service_role` se retiran en 2027.
- Pipeline: `cd pipeline && uv run pytest` y `uv run ruff check . && uv run ruff format --check .` antes de cada PR.
- Secretos solo en `.env` (ignorado) y GitHub Secrets. Presupuesto de infraestructura: $0.
- `docs/` es una bóveda de Obsidian: notas con propiedades YAML (tags, estado, fecha) y enlaces `[[nota]]`; índice en `docs/Inicio.md`; términos nuevos a `docs/glosario.md`.
- Decisiones nuevas de arquitectura → nuevo ADR al final de `docs/decisiones.md`.
- Trabajo voluminoso (archivos largos, boilerplate) se delega a Codex CLI y Claude revisa el diff antes del commit.
- Lo pendiente → issue de GitHub (mientras no exista el repo: `docs/pendientes.md`).
