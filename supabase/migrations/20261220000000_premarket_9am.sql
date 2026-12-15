-- ADR-027: la predicción premarket usa el precio de ES de las 09:00 ET (93,5 % de acierto frente a 87 % a las 08:00).
-- El reloj lanza manana.yml a las 09:15 ET: 14:15 UTC en invierno de EE. UU. y 13:15 UTC en verano.
-- cron.schedule con un nombre existente actualiza ese trabajo.
do $$
begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    perform cron.schedule('manana-invierno', '15 14 * * 1-5', $c$select reloj.lanzar_workflow('manana.yml')$c$);
    perform cron.schedule('manana-verano', '15 13 * * 1-5', $c$select reloj.lanzar_workflow('manana.yml')$c$);
  end if;
end
$$;
