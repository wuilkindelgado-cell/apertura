-- Dividendos por ETF, identificados por su fecha ex-dividendo.

create table public.dividendo (
  serie_id integer not null references public.serie(id),
  fecha date not null,
  monto numeric not null check (monto > 0),
  primary key (serie_id, fecha)
);

alter table public.dividendo enable row level security;

create policy "dividendo_lectura" on public.dividendo
  for select to authenticated using (true);

revoke all on public.dividendo from anon;
grant select on public.dividendo to authenticated;
grant all on public.dividendo to service_role;
