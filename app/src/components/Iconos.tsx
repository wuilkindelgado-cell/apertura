// Set de íconos propio de Oráculo Bursátil (24×24, trazo 1.75 redondeado).
// Cada ícono tiene dos estados, como la barra de pestañas de iOS: contorno (inactivo) y relleno (activo).
import type { ReactNode, SVGProps } from "react"

export interface IconoProps extends SVGProps<SVGSVGElement> {
  activo?: boolean
  size?: number
}

function Base({ activo, size = 24, children, ...props }: IconoProps & { children: ReactNode }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      data-activo={activo ? "" : undefined}
      {...props}
    >
      {children}
    </svg>
  )
}

const relleno = (activo?: boolean) => (activo ? "currentColor" : "none")

/** Hoy: sol que sale sobre el horizonte (la apertura del mercado). */
export function IconoHoy(props: IconoProps) {
  return (
    <Base {...props}>
      <path d="M6.5 16a5.5 5.5 0 0 1 11 0Z" fill={relleno(props.activo)} />
      <path d="M3 19.5h18" />
      <path d="M12 4.5v2.2M5.2 8.2l1.5 1.5M18.8 8.2l-1.5 1.5M2.8 14.2h1.9M19.3 14.2h1.9" />
    </Base>
  )
}

/** Explicación: globo de diálogo con dos líneas de texto. */
export function IconoExplicacion(props: IconoProps) {
  const a = props.activo
  return (
    <Base {...props}>
      <path
        d="M5 4.5h14a2 2 0 0 1 2 2v8.5a2 2 0 0 1-2 2h-7.2L7 20.5v-3.5H5a2 2 0 0 1-2-2V6.5a2 2 0 0 1 2-2Z"
        fill={relleno(a)}
      />
      <path
        d="M7.5 9.2h9M7.5 12.6h5.5"
        stroke={a ? "var(--icono-sobre-relleno, #fff)" : "currentColor"}
      />
    </Base>
  )
}

/** Historial: reloj con flecha que vuelve atrás. */
export function IconoHistorial(props: IconoProps) {
  const a = props.activo
  return (
    <Base {...props}>
      {a && <circle cx="12.5" cy="12" r="5.6" fill="currentColor" stroke="none" />}
      <path d="M4.98 9.26A8 8 0 1 1 4.98 14.74" />
      <path d="M4.4 5.4v4.1h4.1" />
      <path
        d="M12.5 7.8V12l2.9 1.9"
        stroke={a ? "var(--icono-sobre-relleno, #fff)" : "currentColor"}
      />
    </Base>
  )
}

/** Calendario: hoja con anillas y el día marcado. */
export function IconoCalendario(props: IconoProps) {
  const a = props.activo
  return (
    <Base {...props}>
      <rect x="3.5" y="5" width="17" height="15.5" rx="3" fill={relleno(a)} />
      <path d="M3.5 9.8h17" stroke={a ? "var(--icono-sobre-relleno, #fff)" : "currentColor"} />
      <path d="M8 3.2v3.4M16 3.2v3.4" />
      <rect
        x="13.6"
        y="13.2"
        width="3.4"
        height="3.4"
        rx="0.9"
        fill={a ? "var(--icono-sobre-relleno, #fff)" : "currentColor"}
        stroke="none"
      />
    </Base>
  )
}

/** Noticias: periódico doblado, con titular y columnas. */
export function IconoNoticias(props: IconoProps) {
  const a = props.activo
  return (
    <Base {...props}>
      <path
        d="M5 4.5h12.5a1.5 1.5 0 0 1 1.5 1.5v12.5a1.5 1.5 0 0 1-1.5 1.5H6.5A2.5 2.5 0 0 1 4 17.5V6a1.5 1.5 0 0 1 1-1.5Z"
        fill={relleno(a)}
      />
      <path
        d="M7.5 8h7M7.5 11.3h2.7M13 11.3h1.7M7.5 14.5h2.7M13 14.5h1.7"
        stroke={a ? "var(--icono-sobre-relleno, #fff)" : "currentColor"}
      />
      <path d="M18.5 8.5h1.5v9a2.5 2.5 0 0 1-2.5 2.5" />
    </Base>
  )
}

/** Simulación: dos velas japonesas (una baja, una sube). */
export function IconoSimulacion(props: IconoProps) {
  const r = relleno(props.activo)
  return (
    <Base {...props}>
      <path d="M8 3.5v3M8 15.5v3.5M16 3v4M16 17v4" />
      <rect x="5.5" y="6.5" width="5" height="9" rx="1.4" fill={r} />
      <rect x="13.5" y="7" width="5" height="10" rx="1.4" fill={r} />
    </Base>
  )
}

/** Ajustes: tres controles deslizantes. */
export function IconoAjustes(props: IconoProps) {
  const r = relleno(props.activo)
  return (
    <Base {...props}>
      <path d="M4 6.5h9M18.5 6.5H20M4 12h2.5M11 12h9M4 17.5h7M16.5 17.5H20" />
      <circle cx="15.8" cy="6.5" r="2.3" fill={r} />
      <circle cx="8.8" cy="12" r="2.3" fill={r} />
      <circle cx="13.8" cy="17.5" r="2.3" fill={r} />
    </Base>
  )
}
