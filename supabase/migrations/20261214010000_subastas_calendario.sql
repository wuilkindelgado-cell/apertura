-- Amplía las claves de idempotencia para las ingestas de subastas y calendario.

alter table public.subasta_tesoro
  add column cusip text,
  add constraint subasta_tesoro_cusip_fecha_key unique (cusip, fecha);

alter table public.subasta_tesoro
  drop constraint subasta_tesoro_tipo_check,
  add constraint subasta_tesoro_tipo_check
    check (tipo in ('bill', 'note', 'bond', 'TIPS', 'FRN'));

alter table public.evento_economico
  add column fuente text,
  add constraint evento_economico_fecha_hora_nombre_key unique (fecha_hora, nombre);

alter table public.evento_economico
  drop constraint evento_economico_tipo_check,
  add constraint evento_economico_tipo_check
    check (tipo in ('fomc', 'cpi', 'empleo', 'pib', 'pce', 'ppi', 'otro', 'subasta', 'discurso'));
