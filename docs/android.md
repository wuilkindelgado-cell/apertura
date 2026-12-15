---
tags: [app, android]
estado: en-progreso
fecha: 2026-12-14
---

# App Android (Capacitor)

> La app Android es la misma PWA de `app/` empaquetada con **Capacitor 9** en un APK. Volver a [[Inicio]].
> Ver [[glosario]]: *Capacitor*, *APK*.

## Instalarla en un teléfono (sin compilar nada)

1. En GitHub: pestaña **Actions** → la última corrida de **CI** en verde → sección **Artifacts** → descargar
   `apertura-debug-apk` (un `.zip` con `app-debug.apk`).
2. Pasar `app-debug.apk` al teléfono (cable, Drive o WhatsApp a uno mismo) y abrirlo.
3. Android pide permitir "instalar apps de origen desconocido" para esa app (Archivos, Drive…): aceptar solo para esto.

Es un APK de **depuración** firmado con la clave de desarrollo: sirve para uso privado (2 personas), no para la Play Store.

## Compilarla en local

Requisitos: Android Studio (trae el SDK y su propio Java 21+ en `jbr/`).

```bash
cd app
npm run android:sync                    # compila la web (dist/) y la copia al proyecto Android
cd android
JAVA_HOME="/c/Program Files/Android/Android Studio/jbr" ./gradlew assembleDebug
# APK en app/android/app/build/outputs/apk/debug/app-debug.apk
```

Para abrirlo en Android Studio: `npx cap open android` desde `app/`.

## Íconos

Generados con `npx @capacitor/assets generate --android` desde `app/assets/`:
`icon-foreground.png` (flecha 3D sobre fondo transparente), `icon-background.png` (degradado azul noche → verde azulado) e `icon-only.png`.
Las tres imágenes salen de Blender: `D:\blender.exe -b -P app/assets/fuente/icono.py -- app/assets` (≈1,5 min en CPU).
Los íconos de la PWA (`public/`) se recortan de `icon-only.png`.
Android recorta el frente con la forma de cada fabricante (círculo, gota…): es un **ícono adaptativo**.

## Verificado (2026-12-14)

- Emulador Android 15 (API 35): el APK se instala, abre la pantalla Hoy en modo demo y el ícono aparece en el cajón de apps.

## Pendiente

- Notificaciones push con Firebase Cloud Messaging: necesita la cuenta de Firebase ([[configuracion-cuentas]], issue #3).
- Con Supabase real, la app necesita las variables `VITE_SUPABASE_URL` y `VITE_SUPABASE_PUBLISHABLE_KEY` al compilar.
