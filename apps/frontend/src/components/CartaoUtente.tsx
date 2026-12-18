import { motion } from 'motion/react'
import type { ReactNode } from 'react'
import { comIdade } from '../lib/formato'
import type { Prioridade } from '../types'
import CorPrioridade from './CorPrioridade'
import { Avatar } from './ui'
import { cx } from '../lib/cx'

/** Cartão em forma de senha: cabeçalho com o utente, linha picotada e o resto em baixo. */
export default function CartaoUtente({
  senha,
  nome,
  idade,
  prioridade,
  grande = false,
  children,
  className,
  destaque,
}: {
  senha: string
  nome: string
  idade: number | null
  prioridade?: Prioridade | null
  grande?: boolean
  children?: ReactNode
  className?: string
  destaque?: ReactNode
}) {
  return (
    <motion.div layout className={cx('rounded-[6px] border border-linha bg-white', className)}>
      <div className={cx('flex items-start gap-3', grande ? 'p-4 lg:p-5' : 'p-4')}>
        {grande ? (
          <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-4 gap-y-2">
            <span className="font-titulo text-5xl leading-none lg:text-[56px]">{senha}</span>
            <span className="flex items-center gap-2 text-sm">
              <Avatar nome={nome} grande /> {comIdade(nome, idade)}
            </span>
          </div>
        ) : (
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <Avatar nome={nome} grande />
            <div className="min-w-0 leading-tight">
              <div className="font-titulo text-lg">{senha}</div>
              <div className="truncate text-xs text-suave">{comIdade(nome, idade)}</div>
            </div>
          </div>
        )}
        {prioridade !== undefined && <CorPrioridade prioridade={prioridade} className="mt-1 shrink-0 text-xs" />}
      </div>
      {destaque}
      {children && (
        <>
          <div className="recorte [--recorte-fundo:var(--color-fundo)]" />
          <div className="p-4">{children}</div>
        </>
      )}
    </motion.div>
  )
}
