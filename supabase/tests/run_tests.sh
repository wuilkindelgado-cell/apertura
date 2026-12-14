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

# La imagen oficial arranca un servidor temporal para inicializarse y luego lo reinicia: pg_isready puede decir
# "listo" durante el temporal. Se espera el mensaje de fin de inicialización y después una consulta real.
for intento in $(seq 1 60); do
  if docker logs "$contenedor" 2>&1 | grep -q "PostgreSQL init process complete" \
    && docker exec "$contenedor" psql -U postgres -tAc "select 1" >/dev/null 2>&1; then
    break
  fi
  sleep 1
  if [ "$intento" -eq 60 ]; then
    echo "PostgreSQL no estuvo listo a tiempo." >&2
    docker logs "$contenedor" 2>&1 | tail -20 >&2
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
