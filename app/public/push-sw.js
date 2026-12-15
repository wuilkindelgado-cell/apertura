self.addEventListener("push", (event) => {
  let aviso = {}
  try {
    aviso = event.data ? event.data.json() : {}
  } catch {
    aviso = { body: event.data ? event.data.text() : "" }
  }
  event.waitUntil(
    self.registration.showNotification(aviso.title || "Oráculo Bursátil", {
      body: aviso.body || "",
      icon: "/pwa-192x192.png",
      badge: "/pwa-192x192.png",
      tag: aviso.tag,
      data: { url: aviso.url || "/?pestana=noticias" },
    }),
  )
})

self.addEventListener("notificationclick", (event) => {
  event.notification.close()
  const url = event.notification.data?.url || "/?pestana=noticias"
  event.waitUntil(
    clients.matchAll({ type: "window", includeUncontrolled: true }).then((ventanas) => {
      const abierta = ventanas.find(
        (ventana) => new URL(ventana.url).origin === self.location.origin,
      )
      return abierta ? abierta.navigate(url).then(() => abierta.focus()) : clients.openWindow(url)
    }),
  )
})
