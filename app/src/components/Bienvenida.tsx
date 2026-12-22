import { useState } from "react"
import { ArrowDownRight, ArrowUpRight, ShieldAlert } from "lucide-react"
import { Button } from "@/components/ui/button"

const CLAVE = "oraculo:bienvenida:v1"

export function bienvenidaVista() {
  try {
    return localStorage.getItem(CLAVE) === "si"
  } catch {
    return true
  }
}

const PASOS = [
  {
    titulo: "Hola, soy Oráculo",
    texto: [
      "Cada día de bolsa te digo cómo probablemente abre y cómo cierra VOO, un fondo que reúne a las 500 empresas más grandes de EE. UU.",
      "Comparo siempre con el precio de cierre del día anterior.",
    ],
  },
  {
    titulo: "Cómo leer las tarjetas",
    texto: [
      "La flecha dice si irá arriba o abajo de ayer. «Confianza de hoy» dice qué tan seguro estoy ese día.",
      "Si digo «Sin señal clara», es porque no lo sé: es mejor admitirlo que adivinar.",
      "La señal sale a las 9:20 a. m. de Nueva York (8:20 a. m. en Lima) y la del cierre se actualiza cada 10 minutos.",
    ],
  },
  {
    titulo: "Importante",
    texto: [
      "Es un proyecto educativo, no una recomendación para invertir. Puedo equivocarme.",
      "En «Resultados» ves cuántas veces acerté de verdad, día por día, sin trucos.",
    ],
  },
]

/** Tres pantallas para quien abre la app por primera vez. */
export function Bienvenida({ alTerminar }: { alTerminar: () => void }) {
  const [paso, setPaso] = useState(0)
  const ultimo = paso === PASOS.length - 1
  const terminar = () => {
    try {
      localStorage.setItem(CLAVE, "si")
    } catch {
      // Sin almacenamiento se volverá a mostrar; no impide usar la app.
    }
    alTerminar()
  }
  const { titulo, texto } = PASOS[paso]
  return (
    <div className="welcome" role="dialog" aria-modal="true" aria-labelledby="titulo-bienvenida">
      <div className="welcome-card">
        <div className="welcome-art" aria-hidden="true">
          {paso === 0 && <img src="/apple-touch-icon.png" alt="" />}
          {paso === 1 && (
            <span className="welcome-arrows">
              <ArrowUpRight size={40} className="positive" />
              <ArrowDownRight size={40} className="negative" />
            </span>
          )}
          {paso === 2 && <ShieldAlert size={44} />}
        </div>
        <h1 id="titulo-bienvenida">{titulo}</h1>
        {texto.map((parrafo) => (
          <p key={parrafo}>{parrafo}</p>
        ))}
        <div className="welcome-dots" aria-label={`Paso ${paso + 1} de ${PASOS.length}`}>
          {PASOS.map((_, indice) => (
            <span key={indice} className={indice === paso ? "active" : ""} />
          ))}
        </div>
        <div className="welcome-actions">
          {!ultimo && (
            <Button variant="ghost" onClick={terminar}>
              Saltar
            </Button>
          )}
          <Button onClick={() => (ultimo ? terminar() : setPaso(paso + 1))}>
            {ultimo ? "Empezar" : "Siguiente"}
          </Button>
        </div>
      </div>
    </div>
  )
}
