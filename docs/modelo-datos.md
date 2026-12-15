---
tags: [diseño, datos]
estado: para revisar
fecha: 2026-12-14
---

# Modelo de datos — Apertura

> Volver a [[Inicio]] · Sale de: [[requerimientos]] · Lo usa: [[arquitectura]]
> Fuente editable: `modelo-datos.dbml` (extensión vscode-dbml en VS Code).
> Base de datos: PostgreSQL en Supabase. `auth.users` la gestiona Supabase Auth.

## Diagrama entidad-relación

```mermaid
erDiagram
    PERFIL ||--o{ SUSCRIPCION_PUSH : "registra"
    DISPOSITIVO_PUSH ||--o{ ALERTA_PRECIO : "posee"
    PERFIL ||--o{ CARTERA_SIMULADA : "tiene"
    FUENTE ||--o{ NOTICIA : "publica"
    SERIE ||--o{ PRECIO_DIARIO : "tiene"
    SERIE ||--o{ DIVIDENDO : "paga"
    SERIE ||--o{ OBSERVACION : "tiene"
    SERIE ||--o{ PRECIO_PUNTUAL : "captura"
    SERIE ||--o{ MODELO : "es objetivo de"
    SERIE ||--o{ PREDICCION : "es objetivo de"
    SERIE ||--o{ PREDICCION_RANGO : "tiene rango"
    SERIE ||--o{ RESULTADO : "es objetivo de"
    SERIE ||--o{ CARTERA_SIMULADA : "se opera en"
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
    DISPOSITIVO_PUSH {
        bigint id PK
        text endpoint UK "secreto del navegador"
        text p256dh
        text auth
        jsonb avisos
    }
    ALERTA_PRECIO {
        bigint id PK
        bigint dispositivo_id FK
        text tipo "bajo | alto | compra | movimiento"
        numeric umbral "USD o %, null para compra"
        bool activa
        timestamptz ultima_vez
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
        bool es_objetivo "true para VOO y ES=F"
    }
    PRECIO_PUNTUAL {
        int serie_id PK, FK
        timestamptz capturado_en PK "ej. 9:30 y 16:00 ET"
        numeric precio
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
    DIVIDENDO {
        int serie_id PK, FK
        date fecha PK "fecha ex-dividendo ET"
        numeric monto "por participación; mayor que cero"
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
        int serie_id FK "activo objetivo"
        text version UK
        text algoritmo
        timestamptz entrenado_en
        date datos_desde
        date datos_hasta
        real acierto_backtest
        real auc_backtest
        real cobertura_rango "ideal ~0.80"
        jsonb parametros
        bool activo
    }
    PREDICCION {
        bigint id PK
        int modelo_id FK
        int serie_id FK "VOO | ES=F"
        date fecha_objetivo
        text momento "nocturna | premarket"
        timestamptz generada_en
        real prob_alza
        text direccion "alza | baja | neutral"
        text confianza "baja | media | alta"
        real variacion_esperada_pct "percentil 50"
        real rango_bajo_pct "percentil 10"
        real rango_alto_pct "percentil 90"
        jsonb factores "top factores con su peso"
        text explicacion
    }
    PREDICCION_NOTICIA {
        bigint prediccion_id PK, FK
        bigint noticia_id PK, FK
        real peso
    }
    PREDICCION_RANGO {
        bigint id PK
        int serie_id FK "VOO"
        date fecha_objetivo
        text momento "nocturna | premarket"
        text version
        numeric precio_referencia
        real rango_esperado_pct
        real caida_p20_pct
        real subida_p80_pct
        numeric precio_compra
        numeric precio_bajo
        numeric precio_alto
        text evento
        real multiplicador_evento
    }
    RESULTADO {
        date fecha PK
        int serie_id PK, FK
        numeric cierre_anterior
        numeric apertura
        real variacion_pct
        text direccion_real "alza | baja"
        bool dentro_rango "de la premarket"
    }
    CARTERA_SIMULADA {
        bigint id PK
        uuid perfil_id FK
        int serie_id FK "VOO | ES=F"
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
        numeric precio_entrada "VOO: cierre 16:00 · ES: 16:30 ET"
        numeric precio_salida "apertura 9:30 ET"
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
- **Activos objetivo = filas de `SERIE` con `es_objetivo`** (VOO y ES=F): añadir un tercer activo no cambia el esquema.
- **`PREDICCION` única por `(serie_id, fecha_objetivo, momento, modelo_id)`:** evita duplicados si un job se reintenta.
- **`PREDICCION_RANGO`:** rango intradía de VOO calculado con HAR+VIX; hay una fila por fecha y momento. Guarda el
  precio de referencia, el límite de compra y el ajuste por eventos de importancia alta para que el dato mostrado sea auditable.
- **`ALERTA_PRECIO`:** pertenece al dispositivo Web Push, no a un perfil. El endpoint no se expone mediante RLS: la app
  la administra solo con RPC `security definer`. Bajo y alto son de un solo uso; compra y movimiento guardan `ultima_vez`
  para no repetir un aviso dentro del día de Nueva York. Hay un máximo de diez alertas por dispositivo.
- **`PREDICCION` ↔ `RESULTADO` por `(serie_id, fecha)`:** el resultado se conoce después, por eso no hay FK obligatoria;
  se cruzan en una vista `v_acierto`.
- **`PRECIO_PUNTUAL`:** capturas a hora exacta (ES a las 9:30 y 16:00 ET), porque `PRECIO_DIARIO` del ES usa la sesión de 18:00 a 17:00.
- **Paper trading:** si la predicción **nocturna** supera `umbral_prob`, compra simulada (VOO al cierre de 16:00 ET;
  ES a las 16:30 ET) y venta a las 9:30 ET. La premarket no se usa para operar el VOO porque llega con el mercado
  regular cerrado.
- **Seguridad (RLS, *Row Level Security*: reglas de Postgres que filtran filas según quién consulta):**
  cada miembro solo ve sus suscripciones y carteras; predicciones, noticias y resultados son de lectura
  para todos los miembros; solo el *pipeline* (con la clave de servicio) escribe.
- **`EJECUCION_PIPELINE`:** bitácora para monitoreo y la pantalla de salud del admin.
