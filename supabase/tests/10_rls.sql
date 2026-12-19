-- Pruebas de aislamiento y permisos de la política RLS.
do $$
declare
  v_a uuid;
  v_b uuid;
begin
  insert into auth.users (email, raw_user_meta_data)
  values
    ('ana@prueba.local', '{"nombre":"Ana"}'::jsonb),
    ('beto@prueba.local', '{"nombre":"Beto"}'::jsonb);

  select id into v_a from auth.users where email = 'ana@prueba.local';
  select id into v_b from auth.users where email = 'beto@prueba.local';

  if (select nombre from public.perfil where id = v_a) is distinct from 'Ana'
     or (select rol from public.perfil where id = v_a) is distinct from 'miembro'
     or (select nombre from public.perfil where id = v_b) is distinct from 'Beto'
     or (select rol from public.perfil where id = v_b) is distinct from 'miembro' then
    raise exception 'Fallo: el trigger no creó los perfiles de Ana y Beto correctamente';
  end if;

  update public.perfil set rol = 'admin' where id = v_a;
  raise notice 'OK: el trigger creó perfiles de miembro y Ana fue promovida a admin';
end;
$$;

do $$
declare
  v_uno bigint;
  v_dos bigint;
  v_total integer;
  v_fallo boolean;
begin
  execute 'set local role anon';
  perform public.registrar_dispositivo('https://push.prueba/alertas-uno', 'clave', 'auth', '{}'::jsonb);
  perform public.registrar_dispositivo('https://push.prueba/alertas-dos', 'clave', 'auth', '{}'::jsonb);
  select public.guardar_alerta('https://push.prueba/alertas-uno', 'bajo', 600) into v_uno;
  select public.guardar_alerta('https://push.prueba/alertas-dos', 'alto', 660) into v_dos;

  v_fallo := false;
  begin
    perform count(*) from public.alerta_precio;
  exception when insufficient_privilege then
    v_fallo := true;
  end;
  if not v_fallo then
    raise exception 'Fallo: anon pudo leer alerta_precio directamente';
  end if;
  v_fallo := false;
  begin
    insert into public.alerta_precio (dispositivo_id, tipo, umbral)
    values (1, 'bajo', 600);
  exception when insufficient_privilege then
    v_fallo := true;
  end;
  if not v_fallo then
    raise exception 'Fallo: anon pudo escribir alerta_precio directamente';
  end if;
  select count(*) into v_total from public.listar_alertas('https://push.prueba/alertas-uno');
  if v_total <> 1 then
    raise exception 'Fallo: listar_alertas expuso alertas de otro endpoint';
  end if;
  perform public.borrar_alerta('https://push.prueba/alertas-uno', v_dos);
  select count(*) into v_total from public.listar_alertas('https://push.prueba/alertas-dos');
  if v_total <> 1 then
    raise exception 'Fallo: borrar_alerta borró una alerta de otro endpoint';
  end if;
  perform public.borrar_alerta('https://push.prueba/alertas-uno', v_uno);
  select count(*) into v_total from public.listar_alertas('https://push.prueba/alertas-uno');
  if v_total <> 0 then
    raise exception 'Fallo: borrar_alerta no borró la alerta propia';
  end if;
  raise notice 'OK: alerta_precio solo se usa mediante RPC y por su endpoint';
end;
$$;

do $$
declare
  v_a uuid;
  v_b uuid;
  v_serie integer;
  v_modelo integer;
begin
  select id into v_a from auth.users where email = 'ana@prueba.local';
  select id into v_b from auth.users where email = 'beto@prueba.local';
  select id into v_serie from public.serie where codigo = 'VOO';
  if v_serie is null then
    raise exception 'Fallo: no existe la serie VOO sembrada';
  end if;

  insert into public.cartera_simulada (perfil_id, serie_id, nombre)
  values (v_a, v_serie, 'Cartera de Ana'), (v_b, v_serie, 'Cartera de Beto');
  insert into public.modelo (serie_id, version, algoritmo, activo)
  values (v_serie, 'prueba-rls-v1', 'prueba', true)
  returning id into v_modelo;
  insert into public.prediccion (
    modelo_id, serie_id, fecha_objetivo, momento, prob_alza, direccion,
    confianza, rango_bajo_pct, rango_alto_pct, generada_en
  ) values (v_modelo, v_serie, date '2026-12-15', 'premarket', 0.70, 'alza', 'alta', 0.10, 0.50,
    timestamptz '2026-12-15 09:15 America/New_York');
  insert into public.prediccion_rango (
    serie_id, fecha_objetivo, momento, version, precio_referencia, rango_esperado_pct,
    caida_p20_pct, subida_p80_pct, precio_compra, precio_bajo, precio_alto
  ) values (v_serie, date '2026-12-15', 'premarket', 'prueba-rango-v1', 100, 1, -1, 1, 99, 99, 101);
  insert into public.resultado (serie_id, fecha, variacion_pct, direccion_real)
  values (v_serie, date '2026-12-15', 0.30, 'alza');
  insert into public.operacion_simulada (
    cartera_id, fecha, accion, precio_entrada, precio_salida, cantidad, comision, ganancia
  )
  select id, date '2026-12-15', 'compra', 100, 101, 100, 0, 100
  from public.cartera_simulada
  where perfil_id in (v_a, v_b);
  insert into public.dividendo (serie_id, fecha, monto)
  values (v_serie, date '2026-09-28', 1.823457);
  insert into public.ejecucion_pipeline (tarea, estado, registros)
  values ('ingesta', 'ok', 1);
  raise notice 'OK: se creó el escenario de datos para RLS';
end;
$$;

do $$
declare
  v_a uuid;
  v_b uuid;
  v_serie integer;
  v_carteras_b integer;
  v_carteras_a integer;
  v_predicciones integer;
  v_dividendos integer;
  v_vista integer;
  v_evolucion integer;
  v_pipeline integer;
  v_fallo boolean;
begin
  select id into v_a from auth.users where email = 'ana@prueba.local';
  select id into v_b from auth.users where email = 'beto@prueba.local';
  select id into v_serie from public.serie where codigo = 'VOO';
  perform set_config('request.jwt.claim.sub', v_b::text, true);
  execute 'set local role authenticated';

  select count(*) into v_carteras_b from public.cartera_simulada where perfil_id = (select auth.uid());
  select count(*) into v_carteras_a from public.cartera_simulada where perfil_id = v_a;
  if v_carteras_b <> 1 or v_carteras_a <> 0 then
    raise exception 'Fallo: Beto no quedó aislado de las carteras de Ana';
  end if;

  v_fallo := false;
  begin
    insert into public.cartera_simulada (perfil_id, serie_id, nombre)
    values (v_a, v_serie, 'Intento indebido');
  exception when others then
    v_fallo := true;
  end;
  if not v_fallo then
    raise exception 'Fallo: Beto pudo insertar una cartera para Ana';
  end if;

  v_fallo := false;
  begin
    update public.perfil set rol = 'admin' where id = v_b;
  exception when others then
    v_fallo := true;
  end;
  if not v_fallo then
    raise exception 'Fallo: Beto pudo actualizar su propio rol';
  end if;

  select count(*) into v_predicciones from public.prediccion;
  select count(*) into v_vista from public.v_acierto;
  if v_predicciones <> 1 or v_vista <> 1 then
    raise exception 'Fallo: Beto no pudo leer la predicción o v_acierto';
  end if;

  select count(*) into v_evolucion from public.v_cartera_evolucion;
  if v_evolucion <> 1 then
    raise exception 'Fallo: Beto pudo ver la evolución de la cartera de Ana';
  end if;

  select count(*) into v_dividendos from public.dividendo;
  if v_dividendos <> 1 then
    raise exception 'Fallo: Beto no pudo leer dividendos';
  end if;

  v_fallo := false;
  begin
    insert into public.prediccion (modelo_id, serie_id, fecha_objetivo, momento, prob_alza)
    values (1, v_serie, date '2026-12-16', 'premarket', 0.60);
  exception when others then
    v_fallo := true;
  end;
  if not v_fallo then
    raise exception 'Fallo: Beto pudo insertar una predicción';
  end if;

  select count(*) into v_pipeline from public.ejecucion_pipeline;
  if v_pipeline <> 0 then
    raise exception 'Fallo: Beto pudo ver ejecuciones del pipeline';
  end if;
  raise notice 'OK: Beto solo ve sus datos y las lecturas permitidas';
end;
$$;

do $$
declare
  v_a uuid;
  v_pipeline integer;
begin
  select id into v_a from auth.users where email = 'ana@prueba.local';
  perform set_config('request.jwt.claim.sub', v_a::text, true);
  execute 'set local role authenticated';
  select count(*) into v_pipeline from public.ejecucion_pipeline;
  if v_pipeline <> 1 then
    raise exception 'Fallo: Ana admin no puede ver ejecuciones del pipeline';
  end if;
  raise notice 'OK: Ana admin ve las ejecuciones del pipeline';
end;
$$;

do $$
declare
  v_total integer;
  v_esperado integer;
begin
  select count(*) into v_esperado from public.prediccion;
  perform set_config('request.jwt.claim.sub', '', true);
  execute 'set local role anon';

  -- Lectura pública (ADR-020): anon ve las mismas predicciones que existen.
  select count(*) into v_total from public.prediccion;
  if v_total <> v_esperado or v_total = 0 then
    raise exception 'Fallo: anon no ve las predicciones (% de %)', v_total, v_esperado;
  end if;
  perform count(*) from public.v_acierto;
  perform count(*) from public.dividendo;
  perform count(*) from public.cartera_simulada;
  perform count(*) from public.v_cartera_evolucion;
  perform count(*) from public.prediccion_rango;
  perform count(*) from public.prediccion_cierre;
  perform count(*) from public.v_acierto_cierre;

  -- Datos personales: cerrados.
  begin
    perform count(*) from public.perfil;
    raise exception 'Fallo: anon pudo leer perfiles';
  exception when insufficient_privilege then null;
  end;
  begin
    perform count(*) from public.suscripcion_push;
    raise exception 'Fallo: anon pudo leer suscripciones push';
  exception when insufficient_privilege then null;
  end;
  begin
    perform count(*) from public.seleccion_produccion;
    raise exception 'Fallo: anon pudo leer la selección del modelo';
  exception when insufficient_privilege then null;
  end;

  -- Escritura: prohibida.
  begin
    delete from public.prediccion;
    raise exception 'Fallo: anon pudo borrar predicciones';
  exception when insufficient_privilege then null;
  end;
  begin
    delete from public.prediccion_rango;
    raise exception 'Fallo: anon pudo borrar el rango';
  exception when insufficient_privilege then null;
  end;
  begin
    update public.cartera_simulada set capital_inicial = 1;
    raise exception 'Fallo: anon pudo modificar carteras';
  exception when insufficient_privilege then null;
  end;
  raise notice 'OK: anon lee lo público, no ve datos personales y no puede escribir';
end;
$$;

do $$
declare
  v_a uuid;
  v_fallo boolean := false;
  v_total integer;
begin
  select id into v_a from auth.users where email = 'ana@prueba.local';
  perform set_config('request.jwt.claim.sub', v_a::text, true);
  execute 'set local role authenticated';
  begin
    select count(*) into v_total from public.seleccion_produccion;
  exception when insufficient_privilege then
    v_fallo := true;
  end;
  if not v_fallo then
    raise exception 'Fallo: un usuario autenticado pudo leer seleccion_produccion';
  end if;
  raise notice 'OK: usuarios autenticados no pueden leer seleccion_produccion';
end;
$$;

do $$
declare
  v_serie integer;
  v_modelo integer;
  v_fallo boolean;
  v_acerto boolean;
  v_dentro boolean;
begin
  select id into v_serie from public.serie where codigo = 'VOO';
  select id into v_modelo from public.modelo where version = 'prueba-rls-v1';

  v_fallo := false;
  begin
    insert into public.prediccion (modelo_id, serie_id, fecha_objetivo, momento, prob_alza, direccion)
    values (v_modelo, v_serie, date '2026-12-15', 'premarket', 0.60, 'alza');
  exception when unique_violation then
    v_fallo := true;
  end;
  if not v_fallo then
    raise exception 'Fallo: se permitieron predicciones duplicadas';
  end if;

  v_fallo := false;
  begin
    insert into public.prediccion (modelo_id, serie_id, fecha_objetivo, momento, prob_alza, direccion)
    values (v_modelo, v_serie, date '2026-12-16', 'premarket', 0.60, 'sube');
  exception when check_violation then
    v_fallo := true;
  end;
  if not v_fallo then
    raise exception 'Fallo: direccion = sube pasó el CHECK';
  end if;

  select acerto, dentro_rango into v_acerto, v_dentro
  from public.v_acierto
  where serie_id = v_serie and fecha = date '2026-12-15' and momento = 'premarket';
  if v_acerto is distinct from true or v_dentro is distinct from true then
    raise exception 'Fallo: v_acierto calculó valores incorrectos';
  end if;
  raise notice 'OK: restricciones y v_acierto son correctos';
  raise notice 'TODAS LAS PRUEBAS OK';
end;
$$;

do $$
declare
  v_total integer;
  v_clave text;
  v_fallo boolean;
begin
  execute 'set local role anon';

  v_fallo := false;
  begin
    perform count(*) from public.dispositivo_push;
  exception when insufficient_privilege then
    v_fallo := true;
  end;
  if not v_fallo then
    raise exception 'Fallo: anon pudo leer dispositivo_push';
  end if;

  v_fallo := false;
  begin
    insert into public.dispositivo_push (endpoint, p256dh, auth)
    values ('https://push.prueba/directo', 'clave', 'auth');
  exception when insufficient_privilege then
    v_fallo := true;
  end;
  if not v_fallo then
    raise exception 'Fallo: anon pudo insertar dispositivo_push directamente';
  end if;

  perform public.registrar_dispositivo(
    'https://push.prueba/uno', 'clave-inicial', 'auth-inicial', '{"noticias": true}'::jsonb
  );
  execute 'reset role';
  select count(*) into v_total from public.dispositivo_push where endpoint = 'https://push.prueba/uno';
  if v_total <> 1 then
    raise exception 'Fallo: registrar_dispositivo no creó una fila';
  end if;

  execute 'set local role anon';
  perform public.registrar_dispositivo(
    'https://push.prueba/uno', 'clave-nueva', 'auth-nueva', '{"senal": false}'::jsonb
  );
  execute 'reset role';
  select count(*), max(p256dh) into v_total, v_clave
  from public.dispositivo_push
  where endpoint = 'https://push.prueba/uno';
  if v_total <> 1 or v_clave <> 'clave-nueva' then
    raise exception 'Fallo: registrar_dispositivo no actualizó sin duplicar';
  end if;

  execute 'set local role anon';
  v_fallo := false;
  begin
    perform public.registrar_dispositivo('http://x', 'clave', 'auth', '{}'::jsonb);
  exception when others then
    v_fallo := true;
  end;
  if not v_fallo then
    raise exception 'Fallo: registrar_dispositivo aceptó un endpoint http';
  end if;
  perform public.borrar_dispositivo('https://push.prueba/uno');
  execute 'reset role';
  select count(*) into v_total from public.dispositivo_push where endpoint = 'https://push.prueba/uno';
  if v_total <> 0 then
    raise exception 'Fallo: borrar_dispositivo no eliminó la fila';
  end if;
  raise notice 'OK: dispositivo_push solo se usa mediante RPC';
end;
$$;
