#!/usr/bin/env bash
set -euo pipefail

contenedor="apertura-pg-test"
raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

limpiar() {
  docker rm -f "$contenedor" >/dev/null 2>&1 || true
}
trap limpiar EXIT

limpiar
docker run -d --rm --name "$contenedor" -e POSTGRES_PASSWORD=test postgres:16 >/dev/null

for intento in $(seq 1 30); do
  if docker exec "$contenedor" pg_isready -U postgres >/dev/null 2>&1; then
    break
  fi
  sleep 1
  if [ "$intento" -eq 30 ]; then
    echo "PostgreSQL no estuvo listo a tiempo." >&2
    exit 1
  fi
done

ejecutar() {
  MSYS_NO_PATHCONV=1 docker exec -i "$contenedor" psql -U postgres -v ON_ERROR_STOP=1 < "$1"
}

ejecutar "$raiz/supabase/tests/00_stub_supabase.sql"
for migracion in "$raiz"/supabase/migrations/*.sql; do
  echo "== Migración: $(basename "$migracion")"
  ejecutar "$migracion"
done
ejecutar "$raiz/supabase/seed.sql"
ejecutar "$raiz/supabase/seed.sql"
ejecutar "$raiz/supabase/tests/10_rls.sql"
