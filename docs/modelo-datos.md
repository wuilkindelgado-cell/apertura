# Modelo de datos — Apertura

> Versión 0.1 · 2026-12-14. Fuente editable: [modelo-datos.dbml](modelo-datos.dbml) (extensión vscode-dbml).
> Base de datos: PostgreSQL en Supabase. `auth.users` la gestiona Supabase Auth.

## Diagrama entidad-relación

```mermaid
erDiagram
    PERFIL ||--o{ SUSCRIPCION_PUSH : "registra"
    PERFIL ||--o{ CARTERA_SIMULADA : "tiene"
    FUENTE ||--o{ NOTICIA : "publica"
    SERIE ||--o{ PRECIO_DIARIO : "tiene"
    SERIE ||--o{ OBSERVACION : "tiene"
    MODELO ||--o{ PREDICCION : "genera"
    PREDICCION ||--o{ PREDICCION_NOTICIA : "cita"
    NOTICIA ||--o{ PREDICCION_NOTICIA : "es citada"
    RESULTADO ||--o{ PREDICCION : "evalúa (por fecha)"
    CARTERA_SIMULADA ||--o{ OPERACION_SIMULADA : "contiene"
    PREDICCION ||--o{ OPERACION_SIMULADA : "origina"

    PERFIL {
        uuid id PK "= auth.users.id"
        text nombre
        text rol "admin | miembro"
        bool aviso_premarket "default true"
        bool aviso_resultado "default true"
        bool aviso_nocturna "default false"
        timestamptz creado_en
    }
    SUSCRIPCION_PUSH {
        bigint id PK
        uuid perfil_id FK
        text plataforma "web | android"
        text endpoint_o_token
        jsonb claves "p256dh, auth (solo web)"
        timestamptz creado_en
    }
    FUENTE {
        int id PK
        text nombre
        text tipo "rss | api"
        text url
        bool activa
    }
    NOTICIA {
        bigint id PK
        int fuente_id FK
        text titulo
        text url UK
        timestamptz publicada_en
        text resumen
        text categoria "fed | politica | macro | empresas | global"
        real sentimiento "-1 a 1 (FinBERT)"
        real relevancia "0 a 1"
    }
    SERIE {
        int id PK
        text codigo UK "ES=F, ^N225, DGS10, WALCL..."
        text nombre
        text tipo "etf | futuro | indice | bono | divisa | materia_prima | macro"
        text proveedor "yfinance | fred | tesoro"
        text region "EE.UU. | Asia | Europa | Global"
    }
    PRECIO_DIARIO {
        int serie_id PK, FK
        date fecha PK
        numeric apertura
        numeric maximo
        numeric minimo
        numeric cierre
        bigint volumen
    }
    OBSERVACION {
        int serie_id PK, FK
        date fecha PK
        numeric valor "rendimiento, spread, balance Fed..."
    }
    SUBASTA_TESORO {
        bigint id PK
        date fecha
        text tipo "bill | note | bond | TIPS"
        text plazo "10-Year..."
        numeric monto_ofrecido
        numeric tasa_alta
        numeric bid_to_cover
        numeric pct_indirectos
    }
    EVENTO_ECONOMICO {
        bigint id PK
        timestamptz fecha_hora
        text nombre
        text tipo "fomc | cpi | empleo | pib | subasta | discurso"
        smallint importancia "1 a 3"
        text previsto
        text real
        text anterior
    }
    MODELO {
        int id PK
        text version UK
        text algoritmo
        timestamptz entrenado_en
        date datos_desde
        date datos_hasta
        real acierto_backtest
        real auc_backtest
        jsonb parametros
        bool activo
    }
    PREDICCION {
        bigint id PK
        int modelo_id FK
        date fecha_objetivo
        text momento "nocturna | premarket"
        timestamptz generada_en
        real prob_alza
        text direccion "alza | baja | neutral"
        text confianza "baja | media | alta"
        jsonb factores "top factores con su peso"
        text explicacion
    }
    PREDICCION_NOTICIA {
        bigint prediccion_id PK, FK
        bigint noticia_id PK, FK
        real peso
    }
    RESULTADO {
        date fecha PK
        numeric cierre_anterior
        numeric apertura
        real variacion_pct
        text direccion_real "alza | baja"
    }
    CARTERA_SIMULADA {
        bigint id PK
        uuid perfil_id FK
        text nombre
        numeric capital_inicial
        real umbral_prob "ej. 0.55"
        timestamptz creada_en
    }
    OPERACION_SIMULADA {
        bigint id PK
        bigint cartera_id FK
        bigint prediccion_id FK
        date fecha
        text accion "compra | sin_operar"
        numeric precio_entrada "cierre anterior"
        numeric precio_salida "apertura"
        numeric cantidad
        numeric comision
        numeric ganancia
    }
    EJECUCION_PIPELINE {
        bigint id PK
        text tarea "ingesta | nocturna | premarket | resultado | entrenamiento"
        timestamptz inicio
        timestamptz fin
        text estado "ok | error"
        int registros
        text error
    }
```

## Notas de diseño

- **`SERIE` + `PRECIO_DIARIO` / `OBSERVACION`:** en vez de una tabla por mercado, una sola tabla de series.
  Añadir un mercado nuevo (por ejemplo el KOSPI) es insertar una fila, no cambiar el esquema.
- **`PREDICCION` única por `(fecha_objetivo, momento, modelo_id)`:** evita duplicados si un job se reintenta.
- **`PREDICCION` ↔ `RESULTADO` por fecha:** el resultado se conoce después, por eso no hay FK obligatoria;
  se cruzan por `fecha_objetivo = fecha` en una vista `v_acierto`.
- **Paper trading:** compra simulada al **cierre** si la predicción **nocturna** supera `umbral_prob`,
  venta en la **apertura** siguiente. La premarket no se usa para operar porque llega cuando el mercado
  regular está cerrado.
- **Seguridad (RLS, *Row Level Security*: reglas de Postgres que filtran filas según quién consulta):**
  cada miembro solo ve sus suscripciones y carteras; predicciones, noticias y resultados son de lectura
  para todos los miembros; solo el *pipeline* (con la clave de servicio) escribe.
- **`EJECUCION_PIPELINE`:** bitácora para monitoreo y la pantalla de salud del admin.
