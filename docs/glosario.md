---
tags: [referencia]
---

# Glosario

> Términos técnicos del proyecto, explicados una sola vez. Volver a [[Inicio]].

| Término | Qué es |
|---|---|
| **Rango esperado** | Banda de precios en la que normalmente se movería VOO durante el día, calculada con su volatilidad reciente y el VIX. No indica dirección. |
| **Orden límite** | Orden para comprar solo si el precio llega al monto elegido o a uno menor. Si no llega, no se compra. |
| **HAR** | *Heterogeneous Autoregressive*: modelo que combina la volatilidad del último día, semana y mes para estimar la volatilidad del día siguiente. |
| **CI** | *Integración continua*: GitHub ejecuta las pruebas automáticamente en cada pull request y marca ✅ o ❌. |
| **ADR** | *Architecture Decision Record*: nota corta con una decisión técnica, su porqué y lo descartado. Ver [[decisiones]]. |
| **AUC** | Métrica de 0,5 (azar) a 1 (perfecto) que mide qué tan bien el modelo ordena los días de alza por encima de los de baja. |
| **Backtest walk-forward** | Probar el modelo en el pasado avanzando en el tiempo: entrenar hasta el año N, evaluar el año N+1, repetir. Nunca usa datos del futuro. |
| **Bid-to-cover** | En una subasta del Tesoro, cuánto se pidió comprar dividido por lo ofrecido. Más alto = más demanda de deuda de EE. UU. |
| **Calibración** | Ajustar las probabilidades del modelo para que "60 %" ocurra de verdad 6 de cada 10 veces. |
| **Capacitor** | Herramienta que empaqueta una app web como app nativa de Android (APK). |
| **APK** | Archivo instalable de una app Android (como un `.exe` para Windows). El de depuración sirve para uso privado. |
| **Ícono adaptativo** | Ícono de Android en dos capas (frente transparente + fondo); cada teléfono lo recorta con su forma (círculo, gota, cuadrado). |
| **Cron** | Forma estándar de programar tareas por hora ("a las 13:45 UTC de lunes a viernes"). |
| **Conjunto de prueba (*held-out*)** | Datos que se apartan y no se miran mientras se ajusta algo (reglas, modelo); solo se usan al final para medir. Si se mide con los mismos datos con que se ajustó, el resultado sale inflado. |
| **CQR** | *Conformalized Quantile Regression*: ajusta el rango del modelo con sus errores en datos que no vio, para que el "rango del 80 %" contenga de verdad ~8 de cada 10 aperturas. |
| **Línea base** | Regla simple contra la que se compara el modelo (por ejemplo "siempre alza" o "sigue a los futuros"). Si el modelo no le gana, no aporta. |
| **Workflow** | Archivo `.github/workflows/*.yml` que le dice a GitHub Actions qué pasos ejecutar y cuándo (en cada PR, con un cron o a mano). |
| **workflow_dispatch** | Botón "Run workflow" de GitHub Actions para lanzar un workflow a mano, con opciones (p. ej. `forzar`). |
| **Calendario bursátil** | Lista de días y horas en que abre la bolsa de Nueva York (sin fines de semana ni feriados, con cierres tempranos). |
| **Idempotente** | Que se puede ejecutar varias veces con el mismo resultado (p. ej. la semilla no duplica filas). |
| **Feature** | Variable de entrada del modelo, por ejemplo "variación nocturna del futuro ES". |
| **Futuros ES** | Contrato de futuros sobre el S&P 500 (E-mini). Cotiza casi 24 h, de domingo a viernes, así que se mueve durante la noche. |
| **FCM** | *Firebase Cloud Messaging*: servicio gratuito de Google para enviar notificaciones a Android. |
| **FinBERT** | Modelo de lenguaje entrenado con texto financiero que clasifica una noticia como positiva, negativa o neutral. |
| **GitHub Actions** | Servicio de GitHub que ejecuta scripts automáticamente (al subir código o con horario). |
| **Línea base** | Regla simple contra la que se compara el modelo (p. ej. "siempre alza"). |
| **Look-ahead** | Error de usar sin querer datos que aún no existían en el momento de predecir. Hace que el backtest mienta. |
| **Migración** | Archivo SQL numerado por fecha que cambia la estructura de la base de datos. Se aplican en orden y nunca se editan una vez aplicadas. |
| **Paper trading** | Operar con dinero ficticio para medir una estrategia sin arriesgar dinero real. |
| **Pipeline** | Cadena de pasos automáticos: ingesta → features → predicción → explicación → guardado → aviso. |
| **Premarket** | Horario antes de la apertura regular (9:30 ET); los futuros y Asia/Europa ya se mueven. |
| **PWA** | *Progressive Web App*: una página web que se instala como app en el celular (ícono, pantalla completa, notificaciones). |
| **QE / QT** | Compra (QE) o reducción (QT) de bonos por parte de la Fed. Se ve en su balance (serie WALCL de FRED). |
| **Publishable / secret key** | Claves de Supabase. La *publishable* (`sb_publishable_`) va en la app y está limitada por RLS; la *secret* (`sb_secret_`) solo en el pipeline y se salta RLS. |
| **Rango del 80 %** | Intervalo donde debería caer la variación real 8 de cada 10 días. Si cae dentro mucho menos o mucho más, está mal calibrado. |
| **Regresión cuantílica** | Modelo que, en vez de predecir un solo número, predice percentiles (p. ej. el 10 y el 90) y así da un rango. |
| **RLS** | *Row Level Security*: reglas de Postgres que deciden qué filas puede ver cada usuario. |
| **Prueba de mutación** | Romper el código a propósito para comprobar que las pruebas lo detectan. |
| **SHAP** | Método que calcula cuánto empujó cada feature una predicción hacia "alza" o "baja". |
| **SPX** | El índice S&P 500 en sí. No se puede comprar; su valor de apertura es poco fiable. |
| **Staging** | Entorno de prueba, igual al real, donde se prueba antes de dar por buena una versión. |
| **Trigger** | Función que la base de datos ejecuta sola cuando ocurre algo (p. ej. crear el perfil al registrarse un usuario). |
| **Web Push** | Protocolo con el que una PWA recibe avisos incluso cuando no está abierta; cada navegador entrega una suscripción con claves propias. |
| **VAPID** | Par de claves que identifica a Apertura ante el servicio Web Push del navegador. La clave privada queda solo en el pipeline. |
| **security definer** | Función de PostgreSQL que corre con los permisos de su dueño. Permite registrar o borrar una suscripción sin exponer la tabla de dispositivos. |
| **Alerta de precio** | Aviso personal para un dispositivo cuando VOO baja, sube, alcanza el límite orientativo de compra o se mueve un porcentaje elegido. Se revisa cada diez minutos mientras la bolsa está abierta. |
| **En vivo** | Tarjeta de Hoy que muestra la última captura de un minuto de VOO mientras la bolsa está abierta. Indica su hora, la variación frente al cierre anterior y, tras el cierre, conserva la última media hora como «Cierre de hoy». |
| **Confianza de hoy** | Probabilidad que el modelo da a su señal de ese día. Crece con el tamaño del movimiento; se comprobó que coincide con la frecuencia real de aciertos (eso es estar *calibrado*). |
| **Vencimiento de futuros** | Día en que termina un contrato y el mercado pasa al siguiente (marzo, junio, septiembre y diciembre). El cambio de precio entre contratos no es una subida ni una bajada real. |
| **APK** | Archivo instalador de una app Android. Se puede pasar por enlace o WhatsApp e instalar sin Google Play. |
| **Firma (keystore)** | Llave con la que se firma la APK. Android solo deja actualizar una app con otra firmada con la misma llave. |
| **Release** | Versión publicada en GitHub con sus archivos adjuntos (aquí, `oraculo.apk`). `releases/latest` apunta siempre a la última. |
