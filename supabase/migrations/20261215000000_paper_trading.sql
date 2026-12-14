-- Garantiza una sola cartera por activo y usuario, y una operación por fecha.
create unique index cartera_simulada_perfil_id_serie_id_key
  on public.cartera_simulada (perfil_id, serie_id);

create unique index operacion_simulada_cartera_id_fecha_key
  on public.operacion_simulada (cartera_id, fecha);

-- La vista se ejecuta con los permisos del usuario que la consulta, por lo que
-- las políticas de cartera_simulada también protegen su evolución.
-- Comprar y mantener no suma dividendos: es una comparación deliberadamente simple.
create view public.v_cartera_evolucion with (security_invoker = true) as
select
  c.id as cartera_id,
  c.serie_id,
  o.fecha,
  c.capital_inicial + sum(coalesce(o.ganancia, 0)) over (
    partition by c.id order by o.fecha, o.id rows unbounded preceding
  ) as valor_cartera,
  case
    when o.precio_salida is not null and primera.precio_entrada is not null
      then c.capital_inicial * o.precio_salida / primera.precio_entrada
  end as valor_mantener
from public.cartera_simulada c
join public.operacion_simulada o on o.cartera_id = c.id
left join lateral (
  select anterior.precio_entrada
  from public.operacion_simulada anterior
  where anterior.cartera_id = c.id
    and anterior.precio_entrada is not null
  order by anterior.fecha, anterior.id
  limit 1
) primera on true;

grant select on public.v_cartera_evolucion to authenticated;
