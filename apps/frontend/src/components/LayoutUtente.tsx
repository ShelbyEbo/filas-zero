import { motion } from 'motion/react'
import type { ReactNode } from 'react'
import { Link, NavLink } from 'react-router'
import { lerCodigo, NAV_UTENTE } from '../lib/navegacao'
import { ItemBaixo } from './LayoutProfissional'
import Padrao from './Padrao'
import { Logo } from './Zelo'

/** Páginas do utente: painel escuro à esquerda (computador) ou em cima (telemóvel). */
export default function LayoutUtente({
  titulo,
  subtitulo,
  ilustracao,
  children,
  navegacao = true,
  semSimbolo = false,
}: {
  titulo: string
  subtitulo?: string
  ilustracao?: ReactNode
  children: ReactNode
  navegacao?: boolean
  /** O Zelo não aparece ao lado de avisos de urgência. */
  semSimbolo?: boolean
}) {
  return (
    <div className="min-h-dvh bg-fundo lg:grid lg:grid-cols-[minmax(300px,30%)_1fr]">
      <aside className="fundo-grelha relative text-white lg:sticky lg:top-0 lg:flex lg:h-dvh lg:flex-col">
        <div className="px-4 pt-4 pb-3 lg:px-8 lg:pt-8">
          <Link to="/" className="font-titulo text-menta transition hover:opacity-80 lg:text-xl">
            {semSimbolo ? 'Kura' : <Logo altura={30} />}
          </Link>
        </div>
        <motion.div initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.4 }} className="px-4 pb-3 lg:mt-[22vh] lg:px-8">
          <h1 className="text-2xl leading-tight lg:text-[40px]">{titulo}</h1>
          {subtitulo && <p className="mt-1 text-xs text-white/85 lg:mt-2 lg:text-sm">{subtitulo}</p>}
        </motion.div>
        {ilustracao && <div className="mt-auto hidden justify-center px-8 pb-10 lg:flex">{ilustracao}</div>}
        <Padrao className="hidden lg:block" />
        <Padrao tipo="triangulos" className="lg:hidden" />
      </aside>

      <main className="px-4 pt-5 pb-28 lg:px-10 lg:pt-14 lg:pb-14">
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, delay: 0.05 }} className="mx-auto w-full max-w-[460px]">
          {children}
        </motion.div>
      </main>

      {navegacao && <NavegacaoUtente />}
    </div>
  )
}

export function NavegacaoUtente({ sempre = false }: { sempre?: boolean }) {
  const codigo = lerCodigo()
  return (
    <nav className={`fixed inset-x-0 bottom-0 z-30 flex border-t border-linha bg-white pb-[env(safe-area-inset-bottom)] ${sempre ? '' : 'lg:hidden'}`}>
      {NAV_UTENTE.map((i) => {
        const para = i.para === '/senha' && codigo ? `/senha/${codigo}` : i.para
        return (
          <NavLink key={i.para} to={para} end={i.fim} className="flex-1">
            {({ isActive }) => <ItemBaixo activo={isActive} perigo={i.perigo} icone={<i.icone className="size-4" strokeWidth={1.8} />} rotulo={i.rotulo} />}
          </NavLink>
        )
      })}
    </nav>
  )
}
