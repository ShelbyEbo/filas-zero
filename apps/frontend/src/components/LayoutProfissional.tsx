import { AnimatePresence, motion } from 'motion/react'
import { LogOut } from 'lucide-react'
import { Suspense, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router'
import { useAvisos, useEventos, useSessao, useUnidade } from '../lib/contextos'
import { infoPrioridade, linhaUnidade, TEXTO_AVISO } from '../lib/formato'
import { descricaoFuncao, NAV_PROFISSIONAL } from '../lib/navegacao'
import type { Profissional } from '../types'
import Padrao from './Padrao'
import { Logo } from './Zelo'
import { FilaProvider } from './Providers'
import { Avatar, EstadoLigacao, Esqueleto } from './ui'
import { cx } from '../lib/cx'

export default function LayoutProfissional() {
  const { profissional } = useSessao()
  if (!profissional) return null
  return (
    <FilaProvider unidadeId={profissional.unidade_id}>
      <Moldura profissional={profissional} />
    </FilaProvider>
  )
}

function Moldura({ profissional }: { profissional: Profissional }) {
  const { sair } = useSessao()
  const navegar = useNavigate()
  const local = useLocation()
  const itens = NAV_PROFISSIONAL[profissional.papel]

  const terminar = () => {
    sair()
    navegar('/entrar')
  }

  return (
    <div className="min-h-dvh bg-fundo">
      <AlertasUrgentes profissional={profissional} />

      {/* Menu lateral (computador e tablet deitado) */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-56 flex-col bg-tinta text-white lg:flex">
        <Link to="/" className="px-6 pt-7 pb-8 text-menta transition hover:opacity-80">
          <Logo altura={34} />
        </Link>
        <nav className="flex flex-col gap-1 px-3">
          {itens.map((i) => (
            <NavLink key={i.para} to={i.para} end={i.fim} className="relative">
              {({ isActive }) => (
                <span className={cx('relative flex items-center gap-3 rounded-[4px] px-3 py-2.5 text-sm transition', isActive ? 'font-semibold text-tinta' : 'text-white/85 hover:bg-white/5 hover:text-white')}>
                  {isActive && <motion.span layoutId="nav-activo" className="absolute inset-0 rounded-[4px] bg-menta" transition={{ type: 'spring', stiffness: 500, damping: 38 }} />}
                  <i.icone className="relative size-4" strokeWidth={1.8} />
                  <span className="relative">{i.rotulo}</span>
                </span>
              )}
            </NavLink>
          ))}
          <button onClick={terminar} className="flex items-center gap-3 rounded-[4px] px-3 py-2.5 text-left text-sm text-white/85 transition hover:bg-white/5 hover:text-white">
            <LogOut className="size-4" strokeWidth={1.8} /> Sair
          </button>
        </nav>
        <div className="mt-auto">
          <Padrao />
          <div className="flex items-center gap-3 px-6 py-5">
            <Avatar nome={profissional.nome} grande />
            <div className="min-w-0 text-xs leading-snug">
              <div className="truncate font-semibold">{profissional.nome}</div>
              <div className="text-white/70">{descricaoFuncao(profissional)}</div>
            </div>
          </div>
        </div>
      </aside>

      {/* Barra de cima (telemóvel) */}
      <header className="sticky top-0 z-30 flex items-center justify-between bg-tinta px-4 py-3 text-white lg:hidden">
        <Link to="/" className="text-menta">
          <Logo altura={26} />
        </Link>
        <span className="text-xs font-semibold">{profissional.nome}</span>
      </header>

      <main className="pb-24 lg:pb-10 lg:pl-56">
        <AnimatePresence mode="wait">
          <motion.div
            key={local.pathname}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.22, ease: 'easeOut' }}
            className="mx-auto max-w-[1180px] px-4 pt-5 lg:px-8 lg:pt-8"
          >
            <Suspense fallback={<Esqueleto linhas={6} />}>
              <Outlet />
            </Suspense>
          </motion.div>
        </AnimatePresence>
      </main>

      {/* Navegação de baixo (telemóvel) */}
      <nav className="fixed inset-x-0 bottom-0 z-30 flex border-t border-linha bg-white pb-[env(safe-area-inset-bottom)] lg:hidden">
        {itens.map((i) => (
          <NavLink key={i.para} to={i.para} end={i.fim} className="flex-1">
            {({ isActive }) => <ItemBaixo activo={isActive} icone={<i.icone className="size-4" strokeWidth={1.8} />} rotulo={i.rotulo} />}
          </NavLink>
        ))}
        <button onClick={terminar} className="flex-1">
          <ItemBaixo activo={false} icone={<LogOut className="size-4" strokeWidth={1.8} />} rotulo="Sair" />
        </button>
      </nav>
    </div>
  )
}

export function ItemBaixo({ activo, icone, rotulo, perigo }: { activo: boolean; icone: ReactNode; rotulo: string; perigo?: boolean }) {
  return (
    <span className={cx('flex flex-col items-center gap-1 py-2 text-[11px]', activo ? 'font-semibold text-tinta' : perigo ? 'text-erro' : 'text-suave')}>
      <span className="relative grid h-6 w-11 place-items-center">
        {activo && <motion.span layoutId="nav-baixo" className={cx('absolute inset-0 rounded-full', perigo ? 'bg-vermelho/20' : 'bg-menta')} transition={{ type: 'spring', stiffness: 500, damping: 38 }} />}
        <span className="relative">{icone}</span>
      </span>
      {rotulo}
    </span>
  )
}

/** Cabeçalho das páginas: título, unidade com data e hora, e a acção principal. */
export function Cabecalho({ titulo, subtitulo, accao, comHora = true }: { titulo: string; subtitulo?: string; accao?: ReactNode; comHora?: boolean }) {
  const { fila, ligado } = useUnidade()
  const linha = subtitulo ?? linhaUnidade(fila?.unidade.nome, fila?.agora, comHora)
  return (
    <div className="mb-5 flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
      <div>
        <h1 className="text-[28px] leading-tight lg:text-[32px]">{titulo}</h1>
        <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-suave">
          <span>{linha}</span>
          <EstadoLigacao ligado={ligado} />
        </div>
      </div>
      {accao}
    </div>
  )
}

/** Médicos e enfermeiros recebem o AlertaUrgente em qualquer página. */
function AlertasUrgentes({ profissional }: { profissional: Profissional }) {
  const { avisar } = useAvisos()
  useEventos((e) => {
    if (e.tipo === 'AlertaUrgente' && e.dados.motivo) {
      // Aviso ao enfermeiro: sinal de perigo no balcão, utente que piorou, reavaliação pedida.
      const sinalPerigo = e.dados.motivo === 'sinal_perigo'
      if (profissional.papel === 'enfermeiro' || (sinalPerigo && profissional.papel === 'medico'))
        avisar(`${TEXTO_AVISO[e.dados.motivo]}: ${e.dados.senha}`, 'urgente', sinalPerigo ? 'Fazer a triagem já.' : 'Reavaliar o utente.')
    } else if (e.tipo === 'AlertaUrgente' && e.dados.prioridade && (profissional.papel === 'medico' || profissional.papel === 'enfermeiro')) {
      avisar(`Caso urgente: ${e.dados.senha}`, 'urgente', `Prioridade ${infoPrioridade(e.dados.prioridade).nome.toLowerCase()}. Atender primeiro.`)
    }
    if (e.tipo === 'ResultadoPronto' && profissional.papel === 'medico') {
      avisar(`Resultado pronto: ${e.dados.senha}`, 'sucesso', 'Já está na ficha da consulta.')
    }
  })
  return null
}
