import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"
import type { SimulacionDatos } from "@/lib/datos"

const moneda = new Intl.NumberFormat("es-PE", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
})
const numeroCompacto = new Intl.NumberFormat("es-PE", {
  notation: "compact",
  maximumFractionDigits: 1,
})
const monedaCompacta = { format: (valor: number) => "$" + numeroCompacto.format(valor) }

export default function GraficoSimulacion({
  evolucion,
}: {
  evolucion: SimulacionDatos["evolucion"]
}) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={evolucion}>
        <defs>
          <linearGradient id="carteraGradient" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#34c759" stopOpacity={0.35} />
            <stop offset="100%" stopColor="#34c759" stopOpacity={0} />
          </linearGradient>
          <linearGradient id="mantenerGradient" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#8e8e93" stopOpacity={0.12} />
            <stop offset="100%" stopColor="#8e8e93" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} stroke="rgba(128,128,128,.2)" />
        <XAxis
          dataKey="fecha"
          axisLine={false}
          tickLine={false}
          tick={{ fill: "#8e8e93", fontSize: 11 }}
        />
        <YAxis
          domain={([minimo, maximo]) => [Number(minimo) * 0.99, Number(maximo) * 1.01]}
          width={52}
          axisLine={false}
          tickLine={false}
          tick={{ fill: "#8e8e93", fontSize: 11 }}
          tickFormatter={(valor) => monedaCompacta.format(Number(valor))}
        />
        <Tooltip
          formatter={(valor) => moneda.format(Number(valor))}
          contentStyle={{
            background: "var(--fondo-tarjeta)",
            border: "none",
            borderRadius: 10,
          }}
        />
        <Legend />
        <Area
          type="monotone"
          dataKey="cartera"
          name="Señal"
          stroke="#34c759"
          fill="url(#carteraGradient)"
        />
        <Area
          type="monotone"
          dataKey="mantener"
          name="Sin tocar"
          stroke="#8e8e93"
          fill="url(#mantenerGradient)"
        />
      </AreaChart>
    </ResponsiveContainer>
  )
}
