---
tags: [guia, configuracion]
estado: en-progreso
fecha: 2026-12-14
---

# Configuración de cuentas y claves — Apertura

> Volver a [[Inicio]] · Contexto: [[arquitectura]] · Términos: [[glosario]]

Esta guía reúne las cuentas y los valores de configuración que necesita Apertura. Una **variable de entorno** es un dato de configuración que se guarda fuera del código y que el programa lee al ejecutarse. El archivo `.env` local guarda esas variables en tu computadora y no debe subirse a Git.

## Supabase

**Supabase** es el servicio que Apertura usa para su base de datos, autenticación y almacenamiento de archivos del modelo. Un **proyecto** es el espacio aislado donde estarán esos recursos. La **región** es el centro de datos físico que guarda y procesa el proyecto; elige una región cercana al este de Estados Unidos para reducir la distancia con los datos y usuarios previstos.

1. Entra a [supabase.com](https://supabase.com) y crea una cuenta gratuita.
2. Crea un proyecto nuevo y selecciona una región cercana a EE. UU. este, por ejemplo `US East (North Virginia)` si está disponible.
3. Conserva en un gestor de contraseñas la contraseña de la base de datos que te pida crear.
4. En la configuración de autenticación (**Auth**), desactiva el registro público. Así nadie puede crear una cuenta por su cuenta: el administrador invita por correo a cada miembro.
5. En **Settings → API Keys** copia la URL del proyecto, la **publishable key** (empieza por `sb_publishable_`) y crea/copia una **secret key** (empieza por `sb_secret_`). No uses las claves antiguas `anon` y `service_role`: Supabase las retira a principios de 2027.
6. Completa las variables siguientes en `.env`: `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` y `SUPABASE_SECRET_KEY`. Para la app, repite la URL y la publishable key en `VITE_SUPABASE_URL` y `VITE_SUPABASE_PUBLISHABLE_KEY`.

La **URL** identifica la dirección del proyecto. La **publishable key** identifica a un cliente sin privilegios administrativos; las reglas de acceso de la base de datos limitan lo que puede hacer. La **secret key** tiene privilegios administrativos (se salta las reglas RLS) y solo puede usarla el pipeline, nunca la app.

- [x] Proyecto `apertura` creado en `us-east-1` (2026-12-14, con la CLI: `supabase projects create`).
- [x] Registro público desactivado en Auth (verificado con `/auth/v1/settings` → `disable_signup: true`; a mano en el panel: *Authentication → Sign In / Providers →
      Allow new users to sign up*).
- [x] URL, publishable key y secret key guardadas en `.env`.
- [x] Migraciones y seed aplicados con `supabase db push --include-seed` (lleva el registro de migraciones aplicadas).
- [x] `DATABASE_URL` guardada: en **Connect** del proyecto copia la cadena de conexión del *Session pooler* (puerto 5432) y reemplaza `[YOUR-PASSWORD]` por la contraseña de la base de datos. Es secreta: da acceso total a la base.

> **Ojo con el host del pooler:** depende del proyecto (`aws-0-…`, `aws-1-…` o `aws-2-…`). Si sale
> "tenant/user not found", el host es otro: `supabase link` lo guarda en `supabase/.temp/pooler-url`.
> Usa siempre el *Session pooler*: la conexión directa `db.<ref>.supabase.co` solo funciona por IPv6 y
> GitHub Actions usa IPv4.
>
> **No uses `supabase config push` con el `config.toml` por defecto:** además de cerrar el registro,
> desactivaría la confirmación de correo y la autenticación en dos pasos (MFA) del proyecto.

## FRED API (opcional)

> **No hace falta para la V1.** Apertura descarga las series de FRED como CSV público, sin clave (ver [[decisiones]] ADR-014).
> Crea la clave solo si algún día el CSV deja de funcionar.

**FRED API** es la interfaz para que un programa consulte series económicas de la Reserva Federal de St. Louis. Apertura la usa para rendimientos de bonos, curva de tasas, balance de la Fed y calendario económico.

1. Entra a [fred.stlouisfed.org](https://fred.stlouisfed.org) y crea una cuenta gratuita.
2. Solicita una clave de API desde tu cuenta.
3. Copia la clave entregada y guárdala como `FRED_API_KEY` en `.env`.

Una **API** es una forma estandarizada de pedir datos a un servicio desde un programa. La **clave de API** identifica la cuenta que realiza esas solicitudes y permite aplicar sus límites de uso.

- [ ] Cuenta gratuita de FRED creada.
- [ ] `FRED_API_KEY` guardada como secreto.

## Gemini API

**Gemini API** permite que el pipeline solicite a Gemini un texto corto en español. Apertura la usa para explicar los factores y noticias que influyeron en cada predicción; si se alcanza el límite gratuito, usa una plantilla de respaldo.

1. Entra a [aistudio.google.com](https://aistudio.google.com) con una cuenta de Google.
2. Crea una clave de API y selecciona o confirma el uso del plan gratuito disponible.
3. Copia la clave y guárdala como `GEMINI_API_KEY` en `.env`.
4. Revisa antes de usarla las cuotas mostradas por Google AI Studio: son límites de solicitudes o datos para el plan gratuito.

Google AI Studio es el sitio de Google para crear y administrar esta clave. La **cuota** es el máximo de uso permitido durante un periodo determinado.

- [ ] Clave creada en Google AI Studio.
- [ ] `GEMINI_API_KEY` guardada como secreto.

## Firebase

**Firebase** es el servicio de Google que Apertura usa para **FCM** (*Firebase Cloud Messaging*), el sistema que envía notificaciones a la app Android. Una **cuenta de servicio** es una identidad técnica para que el pipeline se autentique ante Firebase sin usar la cuenta personal de alguien.

1. Entra a [console.firebase.google.com](https://console.firebase.google.com) y crea un proyecto gratuito.
2. Añade una app Android al proyecto con el identificador de paquete **`com.apertura.app`** (el `appId` de `app/capacitor.config.ts`); no lo cambies después, porque Android lo usa para reconocer la aplicación.
3. En la configuración del proyecto crea una cuenta de servicio y descarga su archivo JSON.
4. Guarda el JSON en una carpeta privada fuera del repositorio. **NUNCA** lo agregues a Git, ni lo subas junto con el código.
5. En `.env`, asigna a `FIREBASE_SERVICE_ACCOUNT_JSON` la ruta local de ese archivo, por ejemplo `C:\\claves-privadas\\apertura-firebase.json`.
6. Para GitHub Actions, guarda el contenido completo del JSON en GitHub Secrets con el mismo nombre; el flujo de trabajo debe crear un archivo temporal fuera del repositorio y apuntar allí esta variable durante su ejecución.

**JSON** es un formato de texto estructurado para datos de configuración. El identificador de paquete es el nombre técnico y único de una app Android.

- [ ] Proyecto de Firebase creado.
- [ ] App Android registrada con el identificador de paquete correcto.
- [ ] JSON de cuenta de servicio guardado fuera del repositorio.
- [ ] `FIREBASE_SERVICE_ACCOUNT_JSON` configurada con una ruta local o preparada como secreto para GitHub Actions.

## Claves VAPID para Web Push

**Web Push** son notificaciones que recibe la PWA instalada o abierta en un navegador. **VAPID** es el par de claves que identifica al servidor autorizado para enviar esas notificaciones. Apertura usa Web Push para la PWA y FCM para Android.

1. Instala Node.js si todavía no lo tienes.
2. Desde la raíz del repositorio ejecuta:

   ```powershell
   npx web-push generate-vapid-keys
   ```

3. Copia la clave pública en `VAPID_PUBLIC_KEY` y también en `VITE_VAPID_PUBLIC_KEY` para la app.
4. Copia la clave privada en `VAPID_PRIVATE_KEY`.
5. Define `VAPID_SUBJECT` con un contacto válido, normalmente `mailto:tu-correo@ejemplo.com`.

`npx` descarga y ejecuta temporalmente una herramienta de Node.js. La clave pública se puede entregar a la app; la privada solo la usa el pipeline para firmar envíos.

- [ ] Par de claves VAPID generado.
- [ ] Claves pública y privada guardadas en sus variables correspondientes.
- [ ] `VAPID_SUBJECT` contiene un correo de contacto válido.

## Guardar los secretos en GitHub

**GitHub Secrets** es el almacén cifrado de GitHub para datos de configuración que usan los flujos automáticos del repositorio. GitHub oculta su valor en los registros de ejecución. Ejecuta los comandos desde la raíz del repositorio: cada uno pide el valor sin mostrarlo en pantalla. Para `FIREBASE_SERVICE_ACCOUNT_JSON`, pega el contenido completo del JSON, no la ruta local.

```powershell
gh secret set SUPABASE_URL
gh secret set SUPABASE_PUBLISHABLE_KEY
gh secret set SUPABASE_SECRET_KEY
gh secret set DATABASE_URL
gh secret set GEMINI_API_KEY
gh secret set VAPID_PUBLIC_KEY
gh secret set VAPID_PRIVATE_KEY
gh secret set VAPID_SUBJECT
gh secret set FIREBASE_SERVICE_ACCOUNT_JSON
gh secret set VITE_SUPABASE_URL
gh secret set VITE_SUPABASE_PUBLISHABLE_KEY
gh secret set VITE_VAPID_PUBLIC_KEY
```

El comando `gh` es la herramienta de línea de comandos de GitHub. Si no has iniciado sesión, ejecuta antes `gh auth login`. Aunque algunas variables sean públicas, pueden guardarse como Secrets para que el flujo de despliegue reciba toda la configuración desde un solo lugar.

- [ ] Todos los valores requeridos por GitHub Actions están guardados en GitHub Secrets.

## Seguridad de las claves

Estos valores se consideran públicos y pueden aparecer en la app: `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `VAPID_PUBLIC_KEY`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY` y `VITE_VAPID_PUBLIC_KEY`. Que sean públicos no elimina la necesidad de configurar correctamente las reglas de acceso de Supabase.

Estos valores son secretos: `DATABASE_URL`, `SUPABASE_SECRET_KEY`, `FRED_API_KEY`, `GEMINI_API_KEY`, `VAPID_PRIVATE_KEY` y `FIREBASE_SERVICE_ACCOUNT_JSON` (la ruta local y, sobre todo, el contenido del JSON). No los incluyas en el código, capturas, mensajes ni commits. Mantén `.env` ignorado por Git y comparte los secretos solo mediante un gestor de contraseñas o GitHub Secrets. `VAPID_SUBJECT` es un dato de contacto, no una clave; trátalo como público si contiene un correo que puedas compartir.

- [ ] La app solo contiene variables con prefijo `VITE_` que son públicas.
- [ ] No hay claves secretas ni archivos JSON de Firebase en el repositorio.
