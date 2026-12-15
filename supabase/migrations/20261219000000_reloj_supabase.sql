-- Reloj de las tareas automáticas (ADR-025).
-- GitHub Actions nunca disparó los crons de este repositorio. Supabase (pg_cron) hace de reloj: a cada hora
-- llama a la API de GitHub para lanzar el workflow (workflow_dispatch) con pg_net.
-- El token de GitHub (permiso Actions en este repo) vive en Vault con el nombre 'github_reloj_token';
-- se guarda aparte, nunca en una migración.
-- En el Postgres de pruebas (sin pg_cron ni pg_net) solo se crea la función; la programación se omite.

create schema if not exists reloj;
revoke all on schema reloj from public, anon, authenticated;

-- Lanza un workflow de GitHub. Devuelve el id de la petición de pg_net (o null si falta el token).
create or replace function reloj.lanzar_workflow(p_archivo text)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_token text;
begin
  if p_archivo !~ '^[a-z]+\.yml$' then
    raise exception 'Workflow no válido: %', p_archivo;
  end if;
  select decrypted_secret into v_token from vault.decrypted_secrets where name = 'github_reloj_token';
  if v_token is null then
    raise warning 'Falta el secreto github_reloj_token en Vault';
    return null;
  end if;
  return net.http_post(
    url := 'https://api.github.com/repos/wuilkindelgado-cell/apertura/actions/workflows/' || p_archivo || '/dispatches',
    body := jsonb_build_object('ref', 'main'),
    headers := jsonb_build_object(
      'Authorization', 'Bearer ' || v_token,
      'Accept', 'application/vnd.github+json',
      'X-GitHub-Api-Version', '2022-11-28',
      'User-Agent', 'apertura-reloj',
      'Content-Type', 'application/json'
    ),
    timeout_milliseconds := 10000
  );
end;
$$;

revoke all on function reloj.lanzar_workflow(text) from public, anon, authenticated;

do $$
begin
  if not exists (select 1 from pg_available_extensions where name = 'pg_cron')
     or not exists (select 1 from pg_available_extensions where name = 'pg_net') then
    raise notice 'pg_cron o pg_net no disponibles: no se programa el reloj (entorno de pruebas)';
    return;
  end if;
  execute 'create extension if not exists pg_cron with schema pg_catalog';
  execute 'create extension if not exists pg_net with schema extensions';

  -- Horas en UTC. Cada tarea diaria tiene dos horarios (invierno y verano de EE. UU.);
  -- el primer paso del workflow (ventana) decide cuál trabaja.
  perform cron.schedule('manana-invierno', '43 13 * * 1-5', $c$select reloj.lanzar_workflow('manana.yml')$c$);
  perform cron.schedule('manana-verano', '43 12 * * 1-5', $c$select reloj.lanzar_workflow('manana.yml')$c$);
  perform cron.schedule('noche-invierno', '33 21 * * 1-5', $c$select reloj.lanzar_workflow('noche.yml')$c$);
  perform cron.schedule('noche-verano', '33 20 * * 1-5', $c$select reloj.lanzar_workflow('noche.yml')$c$);
  perform cron.schedule('noticias-dia', '7,37 10-23 * * 1-5', $c$select reloj.lanzar_workflow('noticias.yml')$c$);
  perform cron.schedule('noticias-noche', '7,37 0-1 * * 2-6', $c$select reloj.lanzar_workflow('noticias.yml')$c$);
  perform cron.schedule('reentrenamiento', '17 12 * * 0', $c$select reloj.lanzar_workflow('reentrenamiento.yml')$c$);
  -- Limpieza: la tabla de historial de pg_cron crece con cada ejecución.
  perform cron.schedule('limpiar-historial-reloj', '0 3 * * 0',
    $c$delete from cron.job_run_details where end_time < now() - interval '14 days'$c$);
end;
$$;
