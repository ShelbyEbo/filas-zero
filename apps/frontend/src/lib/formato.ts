import type { EpisodioFila, Fila, MotivoAviso, Prioridade } from '../types'

export const PRIORIDADES: { id: Prioridade; nome: string; alvo: string; ponto: string; texto: string }[] = [
  { id: 'vermelho', nome: 'Vermelho', alvo: 'Já', ponto: 'bg-vermelho', texto: 'text-vermelho' },
  { id: 'laranja', nome: 'Laranja', alvo: '10 min', ponto: 'bg-laranja', texto: 'text-laranja' },
  { id: 'amarelo', nome: 'Amarelo', alvo: '60 min', ponto: 'bg-amarelo ring-1 ring-amarelo-borda', texto: 'text-amarelo-borda' },
  { id: 'verde', nome: 'Verde', alvo: '2 horas', ponto: 'bg-verde', texto: 'text-verde' },
  { id: 'azul', nome: 'Azul', alvo: '4 horas', ponto: 'bg-azul', texto: 'text-azul' },
]

export const infoPrioridade = (p: Prioridade) => PRIORIDADES.find((x) => x.id === p)!

export const urgente = (p: Prioridade | null | undefined) => p === 'vermelho' || p === 'laranja'

export function hora(iso?: string | null) {
  if (!iso) return '—'
  return new Date(iso).toLocaleTimeString('pt-PT', { hour: '2-digit', minute: '2-digit' })
}

const MESES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro']

/** "sexta-feira, 18 de Dezembro" */
export function dataLonga(iso: string) {
  const d = new Date(iso)
  const dia = d.toLocaleDateString('pt-PT', { weekday: 'long' })
  return `${dia}, ${d.getDate()} de ${MESES[d.getMonth()]}`
}

/** "Unidade A, sexta-feira, 18 de Dezembro, 09:00" */
export function linhaUnidade(unidade: string | undefined, agora: string | undefined, comHora = true) {
  if (!unidade || !agora) return unidade ?? ''
  return `${unidade}, ${dataLonga(agora)}${comHora ? `, ${hora(agora)}` : ''}`
}

export function duracao(min: number | null | undefined) {
  if (min === null || min === undefined) return '—'
  const m = Math.max(0, Math.round(min))
  if (m < 60) return `${m} min`
  const h = Math.floor(m / 60)
  const r = m % 60
  return r ? `${h} h ${r}` : `${h} h`
}

export const minutosEntre = (de: string, ate: string) => Math.round((new Date(ate).getTime() - new Date(de).getTime()) / 60000)

export const semTitulo = (nome: string) => nome.trim().replace(/^(Dra?|Enfª?|Enf)\.?\s+/i, '')

export const inicial = (nome: string) => semTitulo(nome).charAt(0).toUpperCase()

export const primeiroNome = (nome: string) => nome.trim().split(/\s+/)[0]

export const comIdade = (nome: string, idade: number | null) => (idade === null ? primeiroNome(nome) : `${primeiroNome(nome)}, ${idade}`)

export const passaDoLimite = (e: Pick<EpisodioFila, 'hora_prevista' | 'hora_limite'>) =>
  !!e.hora_prevista && !!e.hora_limite && new Date(e.hora_prevista) > new Date(e.hora_limite)

export const ordinal = (n: number) => `${n}.º`

export const TEXTO_AVISO: Record<MotivoAviso, string> = {
  sinal_perigo: 'Sinal de perigo no balcão',
  piorou: 'Utente diz que piorou',
  reavaliar: 'Direcção pede reavaliação',
}

/** Texto da coluna "Enquanto espera". */
export function enquantoEspera(e: EpisodioFila): { texto: string; tom: 'erro' | 'forte' | 'normal' } | null {
  if (e.aviso) return { texto: TEXTO_AVISO[e.aviso], tom: 'erro' }
  if (passaDoLimite(e)) return { texto: 'Reavaliar e avisar', tom: 'erro' }
  const x = e.exame
  if (!x) return null
  switch (x.estado) {
    case 'pronto':
      return { texto: 'Resultado pronto', tom: 'forte' }
    case 'pedido':
      return { texto: `Espera autorização até às ${hora(x.autorizar_ate)}`, tom: 'normal' }
    case 'autorizado':
      return { texto: `${x.nome}, resultado às ${hora(x.resultado_previsto)}`, tom: 'normal' }
    case 'recusado':
      return { texto: `${x.nome} recusado`, tom: 'normal' }
    case 'expirado':
      return { texto: 'Sem resposta, mantém a hora', tom: 'normal' }
  }
}

/** Estados em que o utente está na lista de espera do médico. */
export const naFila = (e: EpisodioFila) => e.estado === 'triado'

/** Lista de espera ordenada e os números do topo das páginas Fila e Visão geral. */
export function resumoFila(fila: Fila | null) {
  const espera = (fila?.episodios ?? []).filter(naFila).sort((a, b) => (a.posicao ?? 999) - (b.posicao ?? 999))
  const tempos = espera.map((e) => e.espera_min ?? 0)
  return {
    espera,
    media: tempos.length ? Math.round(tempos.reduce((a, b) => a + b, 0) / tempos.length) : 0,
    dentro: espera.filter((e) => !passaDoLimite(e)).length,
    porTriar: (fila?.episodios ?? []).filter((e) => e.estado === 'presente').length,
  }
}
