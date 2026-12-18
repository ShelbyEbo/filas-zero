import { Activity, CalendarDays, ChartLine, ClipboardList, Clock, DoorOpen, House, ListOrdered, Plus, Stethoscope, TestTubeDiagonal, Ticket, TriangleAlert, type LucideIcon } from 'lucide-react'
import type { Papel, Profissional } from '../types'

export interface ItemNav {
  para: string
  rotulo: string
  icone: LucideIcon
  fim?: boolean
}

export const NAV_PROFISSIONAL: Record<Papel, ItemNav[]> = {
  balcao: [
    { para: '/balcao', rotulo: 'Chegadas', icone: DoorOpen, fim: true },
    { para: '/balcao/novo', rotulo: 'Novo registo', icone: Plus },
  ],
  enfermeiro: [
    { para: '/enfermeiro', rotulo: 'Triagem', icone: Activity, fim: true },
    { para: '/enfermeiro/fila', rotulo: 'Fila', icone: ListOrdered },
  ],
  medico: [
    { para: '/medico', rotulo: 'Consulta', icone: Stethoscope, fim: true },
    { para: '/medico/fila', rotulo: 'Fila', icone: ListOrdered },
    { para: '/medico/pedidos', rotulo: 'Pedidos', icone: TestTubeDiagonal },
  ],
  direccao: [
    { para: '/direccao', rotulo: 'Visão geral', icone: ChartLine, fim: true },
    { para: '/direccao/medicos', rotulo: 'Médicos', icone: Stethoscope },
    { para: '/direccao/ontem', rotulo: 'Ontem', icone: Clock },
  ],
}

export const NAV_UTENTE: (ItemNav & { perigo?: boolean })[] = [
  { para: '/', rotulo: 'Início', icone: House, fim: true },
  { para: '/marcar', rotulo: 'Marcar', icone: CalendarDays },
  { para: '/senha', rotulo: 'A minha senha', icone: Ticket },
  { para: '/urgencia', rotulo: 'Urgência', icone: TriangleAlert, perigo: true },
]

export const rotaDoPapel = (papel: Papel) => NAV_PROFISSIONAL[papel][0].para

const FUNCAO: Record<Papel, string> = {
  balcao: 'Recepção',
  enfermeiro: 'Enfermagem',
  medico: 'Medicina',
  direccao: 'Direcção da unidade',
}

export function descricaoFuncao(p: Profissional) {
  const base = FUNCAO[p.papel]
  if (p.papel === 'direccao') return base
  return p.consultorio ? `${base}, ${p.consultorio.charAt(0).toLowerCase()}${p.consultorio.slice(1)}` : base
}

export const ICONE_PEDIDOS = ClipboardList

// Ligação do utente: guardada neste telemóvel para o separador "A minha senha".
const CHAVE_CODIGO = 'fz.codigo'
export const lerCodigo = () => localStorage.getItem(CHAVE_CODIGO)
export const guardarCodigo = (c: string) => localStorage.setItem(CHAVE_CODIGO, c)

export const UNIDADE_PADRAO = Number(import.meta.env.VITE_UNIDADE_ID ?? 1)
