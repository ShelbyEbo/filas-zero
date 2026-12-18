import type {
  ConfigConsulta,
  EcraSala,
  EpisodioDetalhe,
  EpisodioFila,
  EstadoEpisodio,
  EstadoProfissional,
  EstadoUtente,
  Exame,
  Fila,
  Marcacao,
  Painel,
  PedidoExame,
  Prioridade,
  Profissional,
  ResultadoTriagem,
  Sessao,
  TipoExame,
  Unidade,
  Vaga,
} from '../types'

export const BASE = import.meta.env.VITE_API_URL ?? '/api'
const CHAVE_SESSAO = 'fz.sessao'

export class ErroApi extends Error {
  estado: number
  constructor(estado: number, mensagem: string) {
    super(mensagem)
    this.estado = estado
  }
}

export function lerSessao(): Sessao | null {
  try {
    const bruto = localStorage.getItem(CHAVE_SESSAO)
    return bruto ? (JSON.parse(bruto) as Sessao) : null
  } catch {
    return null
  }
}

export function guardarSessao(sessao: Sessao | null) {
  if (sessao) localStorage.setItem(CHAVE_SESSAO, JSON.stringify(sessao))
  else localStorage.removeItem(CHAVE_SESSAO)
}

async function pedido<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  const cabecalhos: Record<string, string> = { Accept: 'application/json' }
  const token = lerSessao()?.token
  if (token) cabecalhos.Authorization = `Bearer ${token}`
  if (corpo !== undefined) cabecalhos['Content-Type'] = 'application/json'

  let resposta: Response
  try {
    resposta = await fetch(`${BASE}${caminho}`, {
      method: metodo,
      headers: cabecalhos,
      body: corpo === undefined ? undefined : JSON.stringify(corpo),
    })
  } catch {
    throw new ErroApi(0, 'Sem ligação ao servidor. Verifique se a API está a correr.')
  }

  if (resposta.status === 401 && token) {
    guardarSessao(null)
    window.dispatchEvent(new Event('fz:sessao-expirada'))
  }

  if (!resposta.ok) {
    let mensagem = `Erro ${resposta.status}`
    try {
      const erro = await resposta.json()
      if (typeof erro?.detail === 'string') mensagem = erro.detail
      else if (Array.isArray(erro?.detail)) mensagem = erro.detail.map((d: { msg: string }) => d.msg).join('; ')
    } catch {
      /* corpo sem JSON */
    }
    throw new ErroApi(resposta.status, mensagem)
  }

  if (resposta.status === 204) return undefined as T
  return (await resposta.json()) as T
}

const get = <T>(c: string) => pedido<T>('GET', c)
const post = <T>(c: string, corpo?: unknown) => pedido<T>('POST', c, corpo ?? {})
const patch = <T>(c: string, corpo: unknown) => pedido<T>('PATCH', c, corpo)

const qs = (params: Record<string, string | number | boolean | undefined | null>) => {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== '') p.set(k, String(v))
  const s = p.toString()
  return s ? `?${s}` : ''
}

export interface DadosTriagem {
  prioridade: Prioridade
  sinais_perigo: string[]
  temperatura: number | null
  oxigenio: number | null
  pulso: number | null
  peso: number | null
}

export interface NovoRegisto {
  unidade_id: number
  episodio_id?: number
  nome: string
  telefone: string
  data_nascimento: string
  tipo_documento: string
  numero_documento: string
  gravida: boolean
  idoso: boolean
  deficiencia: boolean
  sinal_perigo: boolean
}

export interface NovoProfissional {
  unidade_id: number
  nome: string
  numero_ordem: string
  especialidade: string
  consultorio: string
  horario_inicio: string
  horario_fim: string
  telefone: string
  email: string
  pode_autorizar: boolean
  conta_previsao: boolean
}

export const api = {
  // Acesso
  entrar: (email: string, palavra_passe: string) => post<Sessao>('/auth/login', { email, palavra_passe }),

  // Fila e tempo real
  fila: (unidadeId: number) => get<Fila>(`/unidades/${unidadeId}/fila`),
  chamarProximo: (unidadeId: number, etapa: 'triagem' | 'consulta') =>
    post<EpisodioFila | null>('/fila/chamar-proximo', { unidade_id: unidadeId, etapa }),
  sala: (unidadeId: number) => get<EcraSala>(`/unidades/${unidadeId}/sala`),

  // Episódios
  episodio: (id: number) => get<EpisodioDetalhe>(`/episodios/${id}`),
  actualizarEpisodio: (
    id: number,
    dados: {
      estado?: EstadoEpisodio
      prioridade?: Prioridade
      notas?: string
      motivo_confirmado?: string
      destino?: string
    },
  ) => patch<EpisodioFila>(`/episodios/${id}`, dados),
  reavaliar: (id: number) => post<void>(`/episodios/${id}/reavaliar`),
  triagem: (id: number, dados: DadosTriagem) => post<ResultadoTriagem>(`/episodios/${id}/triagem`, dados),
  simularTriagem: (id: number, dados: DadosTriagem) =>
    post<ResultadoTriagem>(`/episodios/${id}/triagem/simular`, dados),

  // Exames: o enfermeiro pede, o médico decide, o laboratório guarda o resultado
  tiposExame: () => get<TipoExame[]>('/exames/tipos'),
  pedirExame: (episodioId: number, tipo: string) => post<Exame>(`/episodios/${episodioId}/exames`, { tipo }),
  decidirExame: (id: number, decisao: 'autorizado' | 'recusado') => patch<Exame>(`/exames/${id}`, { estado: decisao }),
  guardarResultado: (id: number, resultado: string) => patch<Exame>(`/exames/${id}`, { resultado }),
  pedidosExame: (unidadeId: number) => get<PedidoExame[]>(`/unidades/${unidadeId}/exames`),

  // Balcão
  procurarChegada: (unidadeId: number, q: string) =>
    get<EpisodioDetalhe[]>(`/chegadas/procurar${qs({ unidade_id: unidadeId, q })}`),
  confirmarChegada: (episodioId: number, especial: boolean) =>
    post<EpisodioFila>(`/episodios/${episodioId}/chegada`, { especial }),
  proximaSenha: (unidadeId: number) => get<{ senha: string }>(`/unidades/${unidadeId}/proxima-senha`),
  registar: (dados: NovoRegisto) => post<EpisodioFila>('/chegadas', dados),

  // Direcção
  painel: (unidadeId: number) => get<Painel>(`/unidades/${unidadeId}/painel`),
  profissionais: (unidadeId: number) => get<Profissional[]>(`/unidades/${unidadeId}/profissionais`),
  cadastrarProfissional: (dados: NovoProfissional) => post<Profissional>('/profissionais', dados),
  estadoProfissional: (id: number, estado: EstadoProfissional) => patch<Profissional>(`/profissionais/${id}`, { estado }),

  // Configuração
  configConsulta: () => get<ConfigConsulta>('/config/consulta'),

  // Utente
  unidades: (filtro?: { urgencia?: boolean }) => get<Unidade[]>(`/unidades${qs({ urgencia: filtro?.urgencia })}`),
  unidade: (id: number) => get<Unidade>(`/unidades/${id}`),
  vagas: (unidadeId: number, especialidade: string) =>
    get<{ data: string; vagas: Vaga[] }>(`/unidades/${unidadeId}/vagas${qs({ especialidade })}`),
  marcar: (dados: {
    vaga_id: number
    telefone: string
    idade: number | null
    sintomas: string[]
    para_outra_pessoa: boolean
  }) => post<Marcacao>('/marcacoes', dados),
  estadoUtente: (codigo: string) => get<EstadoUtente>(`/utente/${encodeURIComponent(codigo)}`),
  sintoMePior: (codigo: string) => post<void>(`/utente/${encodeURIComponent(codigo)}/pior`),
  desistir: (codigo: string) => post<void>(`/utente/${encodeURIComponent(codigo)}/desistir`),
  avaliar: (dados: { codigo_acesso: string; nota: number; melhorar: string[]; comentario: string }) =>
    post<void>('/avaliacoes', dados),

  // Demonstração
  reiniciarDemo: () => post<void>('/demo/reiniciar'),
}

/** URL do WebSocket, pelo mesmo proxy que a API. canal: "fila" (hospital) ou "sala" (ecrã e utente). */
export function urlCanal(canal: 'fila' | 'sala', unidadeId: number) {
  const base = BASE.startsWith('http') ? BASE.replace(/^http/, 'ws') : `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${BASE}`
  return `${base}/ws/${canal}/${unidadeId}`
}
