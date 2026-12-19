import path from "path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { VitePWA } from "vite-plugin-pwa"
import { defineConfig, loadEnv, type Plugin } from "vite"

/** Abre la conexión con la base de datos mientras todavía se descarga el código. */
function preconectar(): Plugin {
  let url = ""
  return {
    name: "preconectar-supabase",
    configResolved(config) {
      url = loadEnv(config.mode, config.envDir || config.root, "VITE_").VITE_SUPABASE_URL ?? ""
    },
    transformIndexHtml: () =>
      url
        ? [
            {
              tag: "link",
              attrs: { rel: "preconnect", href: new URL(url).origin, crossorigin: "" },
              injectTo: "head-prepend" as const,
            },
          ]
        : [],
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    preconectar(),
    tailwindcss(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["apple-touch-icon.png"],
      workbox: {
        importScripts: ["push-sw.js"],
      },
      manifest: {
        name: "Oráculo Bursátil",
        short_name: "Oráculo",
        description:
          "Predice si la bolsa abre al alza o a la baja y te explica las noticias que la mueven.",
        theme_color: "#0f766e",
        background_color: "#f7faf9",
        display: "standalone",
        lang: "es",
        icons: [
          { src: "pwa-192x192.png", sizes: "192x192", type: "image/png" },
          { src: "pwa-512x512.png", sizes: "512x512", type: "image/png" },
          { src: "maskable-512x512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
        ],
      },
    }),
  ],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
})
