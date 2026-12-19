import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ErroApi, urlCanal } from '../api/client'
import type { EventoTempoReal, Fila } from '../types'

/**
 * Liga ao WebSocket da unidade e volta a ligar sozinho (1s, 2s, 4s… até 15s).
 * canal "fila": FilaActualizada, UtenteChamado, AlertaUrgente, ResultadoPronto.
 * canal "sala": só senha e consultório.
 */
export function useCanal(canal: 'fila' | 'sala', unidadeId: number | null, aoEvento: (e: EventoTempoReal) => void) {
  const [ligado, setLigado] = useState(false)
  const ref = useRef(aoEvento)
  useEffect(() => {
    ref.current = aoEvento
  })

  useEffect(() => {
    if (unidadeId === null) return
    let ws: WebSocket | null = null
    let tentativas = 0
    let temporizador: ReturnType<typeof setTimeout> | undefined
    let fechado = false

    const ligar = () => {
      ws = new WebSocket(urlCanal(canal, unidadeId))
      ws.onopen = () => {
        tentativas = 0
        setLigado(true)
      }
      ws.onmessage = (m) => {
        try {
          // O backend envia {evento, dados, em}; as páginas lêem {tipo, dados}.
          const bruto = JSON.parse(m.data) as { evento?: string; tipo?: string; dados?: unknown }
          ref.current({ tipo: bruto.evento ?? bruto.tipo, dados: bruto.dados } as EventoTempoReal)
        } catch {
          /* mensagem que não é JSON: ignorar */
        }
      }
      ws.onclose = () => {
        setLigado(false)
        if (fechado) return
        temporizador = setTimeout(ligar, Math.min(15000, 1000 * 2 ** tentativas++))
      }
      ws.onerror = () => ws?.close()
    }
    ligar()

    return () => {
      fechado = true
      clearTimeout(temporizador)
      ws?.close()
    }
  }, [canal, unidadeId])

  return ligado
}

/** Carrega uma rota da API e devolve dados, erro e recarregar(). */
export function useCarregar<T>(chave: string | null, carregar: () => Promise<T>) {
  const [estado, setEstado] = useState<{ chave: string | null; dados: T | null; erro: string | null }>({
    chave: null,
    dados: null,
    erro: null,
  })
  const [versao, setVersao] = useState(0)
  const fn = useRef(carregar)
  useEffect(() => {
    fn.current = carregar
  })

  useEffect(() => {
    if (chave === null) return
    let activo = true
    fn.current().then(
      (dados) => activo && setEstado({ chave, dados, erro: null }),
      (e: unknown) => activo && setEstado((s) => ({ chave, dados: s.chave === chave ? s.dados : null, erro: mensagemErro(e) })),
    )
    return () => {
      activo = false
    }
  }, [chave, versao])

  const recarregar = useCallback(() => setVersao((v) => v + 1), [])
  const actual = estado.chave === chave
  return {
    dados: actual ? estado.dados : null,
    erro: actual ? estado.erro : null,
    carregando: chave !== null && (!actual || (estado.dados === null && estado.erro === null)),
    recarregar,
  }
}

export function mensagemErro(e: unknown) {
  if (e instanceof ErroApi) return e.message
  if (e instanceof Error) return e.message
  return 'Algo correu mal.'
}

/** Fila da unidade, sempre actualizada pelo WebSocket. */
export function useFila(unidadeId: number) {
  const { dados, erro, carregando, recarregar } = useCarregar<Fila>(`fila:${unidadeId}`, () => api.fila(unidadeId))
  const ouvintes = useRef(new Set<(e: EventoTempoReal) => void>())
  const espera = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)

  const ligado = useCanal('fila', unidadeId, (evento) => {
    // Vários eventos seguidos dão um só pedido à API.
    clearTimeout(espera.current)
    espera.current = setTimeout(recarregar, 120)
    ouvintes.current.forEach((fn) => fn(evento))
  })

  // Ao voltar a ligar, pode ter perdido eventos: recarrega.
  useEffect(() => {
    if (ligado) recarregar()
  }, [ligado, recarregar])

  const subscrever = useCallback((fn: (e: EventoTempoReal) => void) => {
    ouvintes.current.add(fn)
    return () => {
      ouvintes.current.delete(fn)
    }
  }, [])

  return { fila: dados, erro, carregando, ligado, recarregar, subscrever }
}

/** Relógio que segue a hora do servidor (a demonstração fixa as 09:00). */
export function useRelogio(agoraServidor: string | null | undefined) {
  const [agora, setAgora] = useState<number | null>(null)
  useEffect(() => {
    if (!agoraServidor) return
    const desvio = new Date(agoraServidor).getTime() - Date.now()
    const tique = () => setAgora(Date.now() + desvio)
    tique()
    const t = setInterval(tique, 1000)
    return () => clearInterval(t)
  }, [agoraServidor])
  return agora === null ? null : new Date(agora)
}
