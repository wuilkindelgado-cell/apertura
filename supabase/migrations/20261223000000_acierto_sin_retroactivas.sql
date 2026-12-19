-- Una predicción generada después de la apertura (9:30 ET) ya conocía el resultado:
-- no puede contar como acierto en vivo. Se conserva en la tabla, pero sale de la vista.
create or replace view public.v_acierto with (security_invoker = true) as
select
  p.serie_id,
  r.fecha,
  p.momento,
  p.modelo_id,
  p.prob_alza,
  p.direccion,
  r.direccion_real,
  r.variacion_pct,
  p.rango_bajo_pct,
  p.rango_alto_pct,
  case
    when p.direccion = 'neutral' then null
    else p.direccion = r.direccion_real
  end as acerto,
  r.variacion_pct between p.rango_bajo_pct and p.rango_alto_pct as dentro_rango
from public.prediccion p
join public.resultado r
  on r.serie_id = p.serie_id
 and r.fecha = p.fecha_objetivo
where p.generada_en < ((p.fecha_objetivo + time '09:30') at time zone 'America/New_York');
