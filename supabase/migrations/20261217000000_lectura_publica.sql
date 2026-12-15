-- Lectura pública sin inicio de sesión (ADR-020).
-- La app abre directo: el rol `anon` (visitante sin sesión, el de la clave publicable) puede LEER los datos de
-- mercado, las predicciones, las carteras simuladas y el estado del pipeline. No puede escribir nada.
-- Siguen cerrados para `anon`: perfil (correos y roles), suscripcion_push y seleccion_produccion.

grant select on public.fuente, public.noticia, public.serie, public.precio_puntual,
  public.precio_diario, public.observacion, public.subasta_tesoro, public.evento_economico,
  public.modelo, public.prediccion, public.prediccion_noticia, public.resultado, public.dividendo,
  public.cartera_simulada, public.operacion_simulada, public.ejecucion_pipeline to anon;
grant select on public.v_acierto, public.v_cartera_evolucion to anon;

create policy "fuente_lectura_publica" on public.fuente for select to anon using (true);
create policy "noticia_lectura_publica" on public.noticia for select to anon using (true);
create policy "serie_lectura_publica" on public.serie for select to anon using (true);
create policy "precio_puntual_lectura_publica" on public.precio_puntual for select to anon using (true);
create policy "precio_diario_lectura_publica" on public.precio_diario for select to anon using (true);
create policy "observacion_lectura_publica" on public.observacion for select to anon using (true);
create policy "subasta_tesoro_lectura_publica" on public.subasta_tesoro for select to anon using (true);
create policy "evento_economico_lectura_publica" on public.evento_economico for select to anon using (true);
create policy "modelo_lectura_publica" on public.modelo for select to anon using (true);
create policy "prediccion_lectura_publica" on public.prediccion for select to anon using (true);
create policy "prediccion_noticia_lectura_publica" on public.prediccion_noticia for select to anon using (true);
create policy "resultado_lectura_publica" on public.resultado for select to anon using (true);
create policy "dividendo_lectura_publica" on public.dividendo for select to anon using (true);
create policy "cartera_simulada_lectura_publica" on public.cartera_simulada for select to anon using (true);
create policy "operacion_simulada_lectura_publica" on public.operacion_simulada for select to anon using (true);
create policy "ejecucion_pipeline_lectura_publica" on public.ejecucion_pipeline for select to anon using (true);
