import { infoPrioridade } from '../lib/formato'
import type { Prioridade } from '../types'
import { cx } from '../lib/cx'

export function PontoPrioridade({ prioridade, className }: { prioridade: Prioridade; className?: string }) {
  return <span className={cx('inline-block size-2.5 shrink-0 rounded-full', infoPrioridade(prioridade).ponto, className)} aria-hidden />
}

/** Ponto colorido + nome da cor. A cor nunca vem sozinha: o nome está sempre escrito. */
export default function CorPrioridade({
  prioridade,
  forte = false,
  className,
}: {
  prioridade: Prioridade | null
  forte?: boolean
  className?: string
}) {
  if (!prioridade) return <span className={cx('text-sm text-suave', className)}>Por triar</span>
  return (
    <span className={cx('inline-flex items-center gap-1.5 text-sm', forte && 'font-semibold', className)}>
      <PontoPrioridade prioridade={prioridade} />
      {infoPrioridade(prioridade).nome}
    </span>
  )
}
