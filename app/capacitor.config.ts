import type { CapacitorConfig } from "@capacitor/cli"

// App Android de Oráculo Bursátil: empaqueta la misma PWA (carpeta dist) en un APK.
const config: CapacitorConfig = {
  appId: "com.apertura.app",
  appName: "Oráculo",
  webDir: "dist",
}

export default config
