import type { CapacitorConfig } from "@capacitor/cli"

// App Android de Apertura: empaqueta la misma PWA (carpeta dist) en un APK.
const config: CapacitorConfig = {
  appId: "com.apertura.app",
  appName: "Apertura",
  webDir: "dist",
}

export default config
