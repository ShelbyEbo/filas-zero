import { createContext, useContext, useEffect, useRef } from 'react'
import type { EventoTempoReal, Fila, Profissional, Sessao } from '../types'

// ---------- Sessão ----------
export interface ContextoSessao {
  sessao: Sessao | null
  profissional: Profissional | null
  entrar: (email: string, palavraPasse: string) => Promise<Sessao>
  sair: () => void
}
export const SessaoContexto = createContext<ContextoSessao | null>(null)
export function useSessao() {
  const c = useContext(SessaoContexto)
  if (!c) throw new Error('useSessao fora do SessaoProvider')
  return c
}

// ---------- Avisos (toasts) ----------
export type TomAviso = 'info' | 'sucesso' | 'urgente' | 'erro'
export interface ContextoAvisos {
  avisar: (texto: string, tom?: TomAviso, detalhe?: string) => void
}
export const AvisosContexto = createContext<ContextoAvisos>({ avisar: () => {} })
export const useAvisos = () => useContext(AvisosContexto)

// ---------- Fila da unidade (um só WebSocket por ecrã) ----------
export interface ContextoUnidade {
  unidadeId: number
  fila: Fila | null
  erro: string | null
  carregando: boolean
  ligado: boolean
  recarregar: () => void
  subscrever: (fn: (e: EventoTempoReal) => void) => () => void
}
export const UnidadeContexto = createContext<ContextoUnidade | null>(null)
export function useUnidade() {
  const c = useContext(UnidadeContexto)
  if (!c) throw new Error('useUnidade fora do FilaProvider')
  return c
}

/** Corre fn a cada evento em tempo real da unidade. */
export function useEventos(fn: (e: EventoTempoReal) => void) {
  const { subscrever } = useUnidade()
  const ref = useRef(fn)
  useEffect(() => {
    ref.current = fn
  })
  useEffect(() => subscrever((e) => ref.current(e)), [subscrever])
}
