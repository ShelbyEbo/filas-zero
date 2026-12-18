import { motion } from 'motion/react'
import { SINAIS_VITAIS } from '../lib/vocabulario'
import { cx } from '../lib/cx'

type Sinal = keyof typeof SINAIS_VITAIS

/** Barra com a faixa normal a menta e um ponto no valor (vermelho fora do normal). */
export default function BarraSinal({ sinal, valor, className }: { sinal: Sinal; valor: number | null; className?: string }) {
  const [min, de, ate, max] = SINAIS_VITAIS[sinal].escala
  const pos = (v: number) => Math.min(100, Math.max(0, ((v - min) / (max - min)) * 100))
  const fora = valor !== null && (valor < de || valor > ate)
  return (
    <div className={cx('relative h-2', className)} aria-hidden>
      <div className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-linha" />
      <div className="absolute top-1/2 h-1 -translate-y-1/2 rounded-full bg-menta" style={{ left: `${pos(de)}%`, width: `${pos(ate) - pos(de)}%` }} />
      {valor !== null && !Number.isNaN(valor) && (
        <motion.div
          className={cx('absolute top-1/2 size-2 -translate-x-1/2 -translate-y-1/2 rounded-full', fora ? 'bg-vermelho' : 'bg-tinta')}
          initial={false}
          animate={{ left: `${pos(valor)}%`, scale: fora ? [1, 1.5, 1] : 1 }}
          transition={{ type: 'spring', stiffness: 260, damping: 24 }}
        />
      )}
    </div>
  )
}

export function LinhaSinal({ sinal, valor }: { sinal: Sinal; valor: number | null }) {
  const info = SINAIS_VITAIS[sinal]
  return (
    <div>
      <div className="flex justify-between text-sm">
        <span>{info.nome}</span>
        <span className="font-semibold">{valor === null ? '—' : `${valor.toLocaleString('pt-PT')}${info.unidade === '%' ? '%' : ` ${info.unidade}`}`}</span>
      </div>
      <BarraSinal sinal={sinal} valor={valor} className="mt-2" />
    </div>
  )
}
