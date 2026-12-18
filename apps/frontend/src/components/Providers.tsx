import { AnimatePresence, motion } from 'motion/react'
import { AlertTriangle, Check, Info, X } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, guardarSessao, lerSessao } from '../api/client'
import { AvisosContexto, SessaoContexto, UnidadeContexto, type TomAviso } from '../lib/contextos'
import { useFila } from '../hooks/useFila'
import type { Sessao } from '../types'
import { cx } from '../lib/cx'

export function SessaoProvider({ children }: { children: ReactNode }) {
  const [sessao, setSessao] = useState<Sessao | null>(lerSessao)

  useEffect(() => {
    const expirou = () => setSessao(null)
    window.addEventListener('fz:sessao-expirada', expirou)
    return () => window.removeEventListener('fz:sessao-expirada', expirou)
  }, [])

  const entrar = useCallback(async (email: string, palavraPasse: string) => {
    const s = await api.entrar(email, palavraPasse)
    guardarSessao(s)
    setSessao(s)
    return s
  }, [])

  const sair = useCallback(() => {
    guardarSessao(null)
    setSessao(null)
  }, [])

  const valor = useMemo(() => ({ sessao, profissional: sessao?.profissional ?? null, entrar, sair }), [sessao, entrar, sair])
  return <SessaoContexto.Provider value={valor}>{children}</SessaoContexto.Provider>
}

interface Aviso {
  id: number
  texto: string
  detalhe?: string
  tom: TomAviso
}

const ESTILO_AVISO: Record<TomAviso, { caixa: string; icone: typeof Info }> = {
  info: { caixa: 'bg-tinta text-white', icone: Info },
  sucesso: { caixa: 'bg-tinta text-white', icone: Check },
  urgente: { caixa: 'bg-vermelho text-white', icone: AlertTriangle },
  erro: { caixa: 'bg-white text-erro border border-erro/40', icone: AlertTriangle },
}

let proximoId = 1

export function AvisosProvider({ children }: { children: ReactNode }) {
  const [avisos, setAvisos] = useState<Aviso[]>([])

  const fechar = useCallback((id: number) => setAvisos((a) => a.filter((x) => x.id !== id)), [])

  const avisar = useCallback(
    (texto: string, tom: TomAviso = 'info', detalhe?: string) => {
      const id = proximoId++
      setAvisos((a) => [...a.slice(-3), { id, texto, tom, detalhe }])
      setTimeout(() => fechar(id), tom === 'urgente' ? 12000 : 5000)
    },
    [fechar],
  )

  const valor = useMemo(() => ({ avisar }), [avisar])

  return (
    <AvisosContexto.Provider value={valor}>
      {children}
      <div className="pointer-events-none fixed inset-x-3 top-3 z-50 flex flex-col items-center gap-2 lg:inset-x-auto lg:top-auto lg:right-5 lg:bottom-5 lg:items-end" aria-live="polite">
        <AnimatePresence initial={false}>
          {avisos.map((a) => {
            const { caixa, icone: Icone } = ESTILO_AVISO[a.tom]
            return (
              <motion.div
                key={a.id}
                layout
                initial={{ opacity: 0, y: -12, scale: 0.96 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, x: 40, transition: { duration: 0.2 } }}
                transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                role={a.tom === 'urgente' ? 'alert' : 'status'}
                className={cx('pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-md px-4 py-3 shadow-lg', caixa)}
              >
                <Icone className={cx('mt-0.5 size-4 shrink-0', a.tom === 'urgente' && 'animate-pulsar', a.tom === 'sucesso' && 'text-menta')} />
                <div className="min-w-0 flex-1 text-sm">
                  <div className="font-semibold">{a.texto}</div>
                  {a.detalhe && <div className="mt-0.5 opacity-80">{a.detalhe}</div>}
                </div>
                <button onClick={() => fechar(a.id)} className="opacity-60 transition hover:opacity-100" aria-label="Fechar">
                  <X className="size-4" />
                </button>
              </motion.div>
            )
          })}
        </AnimatePresence>
      </div>
    </AvisosContexto.Provider>
  )
}

/** Uma só ligação à fila (HTTP + WebSocket) para todas as páginas do hospital. */
export function FilaProvider({ unidadeId, children }: { unidadeId: number; children: ReactNode }) {
  const f = useFila(unidadeId)
  const valor = useMemo(() => ({ unidadeId, ...f }), [unidadeId, f])
  return <UnidadeContexto.Provider value={valor}>{children}</UnidadeContexto.Provider>
}
