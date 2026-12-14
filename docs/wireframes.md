---
tags: [diseño, wireframes]
estado: para revisar
fecha: 2026-12-14
---

# Wireframes

> Bocetos de cada pantalla, **sin diseño final**: solo qué hay en cada pantalla y dónde.
> Salen de: [[requerimientos]] (§3.3) · Datos que muestran: [[modelo-datos]] · Piezas: [[arquitectura]]

**Cómo editarlos:** abre cualquier `wireframes/*.excalidraw` en VS Code (extensión Excalidraw) y dibuja encima.
**Cómo actualizar las imágenes de esta nota:** `python tools/excalidraw_a_svg.py`.

## 1. Login
Entrada solo por invitación con enlace mágico al correo (Supabase Auth).
![[01-login.svg]]

## 2. Hoy (pantalla principal)
Predicción del día, probabilidad, confianza y resumen de mercados globales.
![[02-hoy.svg]]

## 3. Explicación
Texto de la IA, los 5 factores que más pesaron (SHAP) y las noticias clave.
![[03-explicacion.svg]]

## 4. Historial
Acierto a 7 días, 30 días y total, comparado con las líneas base.
![[04-historial.svg]]

## 5. Calendario económico
Eventos del día y de la semana: FOMC, inflación, empleo, subastas.
![[05-calendario.svg]]

## 6. Simulación (paper trading)
Cartera ficticia frente a "comprar y mantener".
![[06-simulacion.svg]]

## 7. Ajustes y Admin
Preferencias de aviso; para el admin: invitar, estado del pipeline y versión del modelo.
![[07-ajustes-admin.svg]]
