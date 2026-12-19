// Ligação à API FastAPI (apps/backend). As páginas usam os tipos de ../types; este
// ficheiro traduz das rotas e do vocabulário do backend para esses tipos.
//
// Diferenças de vocabulário (backend → ecrãs):
//   episódio: em_atendimento → em_consulta, concluido → atendido
//   exame:    em_curso → autorizado
//   circuito rápido (sem triagem): aparece na lista de espera como "triado", sem cor.

import type {
  ConfigConsulta,
  EcraSala,
  MotivoAviso,
  EpisodioDetalhe,
  EpisodioFila,
  EstadoEpisodio,
  EstadoExame,
  EstadoProfissional,
  EstadoUtente,
  Exame,
  Fila,
  Marcacao,
  Painel,
  PainelMunicipio,
  PassoPercurso,
  PedidoExame,
  Prioridade,
  Profissional,
  ResultadoTriagem,
  Sessao,
  TipoExame,
  Triagem,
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

/** Funções que o backend ainda não tem: a página mostra a mensagem em vez de falhar em silêncio. */
/** {"07": 3, "10": 5} → por ordem de hora. Em JS as chaves "10" passam à frente de "07". */
const porHora = (contagens: Record<string, number>) =>
  Object.entries(contagens)
    .map(([h, total]) => ({ hora: Number(h), total }))
    .sort((a, b) => a.hora - b.hora)

const naoDisponivel = (o_que: string) => Promise.reject(new ErroApi(501, `${o_que} ainda não está disponível nesta versão.`))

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

const maiuscula = (s: string) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s)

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
      // Erros do domínio: {erro, mensagem}. Validação do FastAPI: {detail: [...]}.
      if (typeof erro?.mensagem === 'string') mensagem = maiuscula(erro.mensagem)
      else if (typeof erro?.detail === 'string') mensagem = maiuscula(erro.detail)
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

const qs = (params: Record<string, string | number | boolean | undefined | null>) => {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== '') p.set(k, String(v))
  const s = p.toString()
  return s ? `?${s}` : ''
}

// ---------------------------------------------------------------------------------------
// Formas do backend (só o que se usa) e tradução para os tipos dos ecrãs
// ---------------------------------------------------------------------------------------

type EstadoEpisodioApi = 'marcado' | 'presente' | 'triado' | 'chamado' | 'em_atendimento' | 'concluido' | 'faltou' | 'desistiu' | 'cancelado'
type EstadoExameApi = 'pedido' | 'em_curso' | 'recusado' | 'pronto'

interface ExameApi {
  id: number
  episodio_id: number
  tipo: string
  nome: string
  duracao_min: number
  estado: EstadoExameApi
  pedido_por_nome: string | null
  pedido_em: string | null
  decidido_por_nome: string | null
  decidido_em: string | null
  autorizar_ate: string | null
  resultado: string | null
  resultado_em: string | null
  resultado_previsto: string | null
}

interface LinhaDiaApi {
  id: number
  senha: string
  nome: string
  idade: number | null
  estado: EstadoEpisodioApi
  circuito: 'normal' | 'rapido'
  origem: 'marcado' | 'espontaneo'
  grupo_prioritario: string | null
  prioridade: Prioridade | null
  hora_marcada: string | null
  hora_chegada: string | null
  triado_em: string | null
  espera_min: number | null
  hora_limite: string | null
  hora_estimada: string | null
  posicao: number | null
  exame: ExameApi | null
  medico_id: number | null
  medico_nome: string | null
  consultorio: string | null
  chamado_em: string | null
  atendido_em: string | null
  aviso: MotivoAviso | null
}

interface DetalheApi extends LinhaDiaApi {
  triagem: Triagem | null
  exames: ExameApi[]
  tipo_documento: string | null
  data_nascimento: string | null
}

interface UnidadeApi {
  id: number
  nome: string
  municipio: string
  nivel: number
  nivel_nome: string | null
  modulos: { marcacao: boolean; exames: boolean; dar_tempo: boolean }
  urgencia_24h: boolean
  especialidades: string[]
  consultorios: string[]
}

interface ProfissionalApi {
  id: number
  unidade_id: number
  nome: string
  papel: Profissional['papel'] | 'farmacia'
  especialidade: string | null
  consultorio: string | null
  activo: boolean
}

interface RespostaTriagemApi {
  posicao: number | null
  minutos_estimados: number | null
  hora_estimada: string | null
  hora_limite: string | null
  sugestoes: { exame: string; sintoma: string; duracao_min: number; margem_min: number; tempo_espera_min: number }[]
}

const ESTADO_EPISODIO: Record<EstadoEpisodioApi, EstadoEpisodio> = {
  marcado: 'marcado',
  presente: 'presente',
  triado: 'triado',
  chamado: 'chamado',
  em_atendimento: 'em_consulta',
  concluido: 'atendido',
  faltou: 'faltou',
  desistiu: 'desistiu',
  cancelado: 'desistiu',
}

const ESTADO_EXAME: Record<EstadoExameApi, EstadoExame> = {
  pedido: 'pedido',
  em_curso: 'autorizado',
  recusado: 'recusado',
  pronto: 'pronto',
}

function paraExame(x: ExameApi): Exame {
  return { ...x, estado: ESTADO_EXAME[x.estado] }
}

function paraEpisodio(e: LinhaDiaApi): EpisodioFila {
  // O circuito rápido não tem triagem: entra directamente na lista de espera.
  const estado = e.circuito === 'rapido' && e.estado === 'presente' ? 'triado' : ESTADO_EPISODIO[e.estado]
  return {
    id: e.id,
    senha: e.senha,
    nome: e.nome,
    idade: e.idade,
    estado,
    prioridade: e.prioridade,
    com_marcacao: e.origem === 'marcado',
    especial: e.grupo_prioritario !== null,
    hora_marcada: e.hora_marcada,
    hora_chegada: e.hora_chegada,
    triado_em: e.triado_em,
    espera_min: e.espera_min,
    hora_limite: e.hora_limite,
    hora_prevista: e.hora_estimada,
    posicao: e.posicao,
    queixas: null,
    exame: e.exame ? paraExame(e.exame) : null,
    medico_id: e.medico_id,
    medico_nome: e.medico_nome,
    consultorio: e.consultorio,
    chamado_em: e.chamado_em,
    atendido_em: e.atendido_em,
    aviso: e.aviso,
  }
}

const DOCUMENTO_API: Record<string, string> = { bi: 'BI', cedula: 'Cédula', nenhum: 'Sem documento' }

function paraDetalhe(e: DetalheApi): EpisodioDetalhe {
  return {
    ...paraEpisodio(e),
    triagem: e.triagem,
    exames: e.exames.map(paraExame),
    tipo_documento: e.tipo_documento ? (DOCUMENTO_API[e.tipo_documento] ?? e.tipo_documento) : null,
    acompanhante: null,
    telefone: null,
    data_nascimento: e.data_nascimento,
  }
}

function paraProfissional(p: ProfissionalApi): Profissional {
  return {
    id: p.id,
    unidade_id: p.unidade_id,
    nome: p.nome,
    papel: p.papel as Profissional['papel'],
    especialidade: p.especialidade,
    consultorio: p.consultorio,
    estado: p.activo ? 'activo' : 'em_pausa',
  }
}

const paraUnidade = (u: UnidadeApi): Unidade => ({ ...u, distancia_km: null })

async function dia(unidadeId: number): Promise<Fila> {
  const d = await get<{ unidade: UnidadeApi; agora: string; medicos_activos: number; episodios: LinhaDiaApi[] }>(`/unidades/${unidadeId}/dia`)
  return {
    unidade: paraUnidade(d.unidade),
    agora: d.agora,
    medicos_activos: d.medicos_activos,
    episodios: d.episodios.filter((e) => e.estado !== 'cancelado').map(paraEpisodio),
  }
}

function paraResultadoTriagem(r: RespostaTriagemApi, tipos: TipoExame[]): ResultadoTriagem {
  const s = r.sugestoes[0]
  let sugestao: ResultadoTriagem['sugestao'] = null
  if (s && r.hora_estimada) {
    const consulta = new Date(r.hora_estimada).getTime()
    const agora = consulta - s.tempo_espera_min * 60000
    sugestao = {
      tipo: s.exame,
      nome: tipos.find((t) => t.tipo === s.exame)?.nome ?? s.exame,
      duracao_min: s.duracao_min,
      margem_min: s.margem_min,
      minutos_ate_consulta: Math.round(s.tempo_espera_min),
      resultado_as: new Date(agora + s.duracao_min * 60000).toISOString(),
      consulta_as: r.hora_estimada,
      autorizar_ate: new Date(consulta - (s.duracao_min + s.margem_min) * 60000).toISOString(),
    }
  }
  return {
    posicao: r.posicao ?? 1,
    hora_prevista: r.hora_estimada ?? new Date().toISOString(),
    hora_limite: r.hora_limite,
    sugestao,
  }
}

let tiposEmCache: Promise<TipoExame[]> | null = null
const tiposExame = () => (tiposEmCache ??= get<TipoExame[]>('/exames/tipos').catch((e) => ((tiposEmCache = null), Promise.reject(e))))

function percurso(e: { estado: EstadoEpisodio; hora_marcada: string | null; hora_chegada: string | null; hora_chamada: string | null; hora_estimada: string | null }): PassoPercurso[] {
  const ordem: EstadoEpisodio[] = ['marcado', 'presente', 'triado', 'chamado', 'atendido']
  const i = Math.max(0, ordem.indexOf(e.estado === 'em_consulta' ? 'chamado' : e.estado))
  const passo = (n: number, etapa: string, descricao: string, hora: string | null): PassoPercurso => ({
    etapa,
    descricao,
    hora,
    estado: n < i ? 'feito' : n === i ? 'agora' : 'por_fazer',
  })
  return [
    passo(0, 'Marcação', 'Hora marcada', e.hora_marcada),
    passo(1, 'Chegada', 'Confirmada no balcão', e.hora_chegada),
    passo(2, 'Triagem', 'Na fila, por prioridade', e.hora_estimada),
    passo(3, 'Consulta', 'Chamado para o consultório', e.hora_chamada),
    passo(4, 'Fim', 'Consulta terminada', null),
  ]
}

/** Dia de Luanda (AAAA-MM-DD) do dia anterior a `iso`. */
function diaAnterior(iso: string) {
  const d = new Date(`${iso}T12:00:00Z`)
  d.setUTCDate(d.getUTCDate() - 1)
  return d.toISOString().slice(0, 10)
}

const ETAPAS: Record<string, string> = { recepcao: 'Recepção', triagem: 'Espera após triagem', consultorio: 'Consultório' }

// ---------------------------------------------------------------------------------------
// Pedidos que as páginas fazem
// ---------------------------------------------------------------------------------------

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
  especialidade: string
  consultorio: string
}

export type GrupoPrioritario = 'gravida' | 'idoso' | 'deficiencia' | 'crianca_colo'

const DOCUMENTO: Record<string, string> = { BI: 'bi', Cédula: 'cedula', 'Sem documento': 'nenhum' }

const corpoTriagem = (d: DadosTriagem) => ({
  prioridade: d.prioridade,
  sinais_perigo: d.sinais_perigo,
  temperatura: d.temperatura,
  oxigenio: d.oxigenio,
  pulso: d.pulso,
  peso: d.peso,
})

export const api = {
  // Acesso: o backend usa o nome de utilizador (medico1, balcao1...), não o email.
  entrar: async (utilizador: string, palavra_passe: string): Promise<Sessao> => {
    const r = await post<{ access_token: string; profissional: ProfissionalApi }>('/login', { utilizador, palavra_passe })
    return { token: r.access_token, profissional: paraProfissional(r.profissional) }
  },

  // Fila e tempo real
  fila: dia,
  /** Triagem: o próximo presente (só escolhe, não grava). Consulta: o backend chama e bloqueia o utente. */
  chamarProximo: async (unidadeId: number, etapa: 'triagem' | 'consulta'): Promise<EpisodioFila | null> => {
    if (etapa === 'triagem') {
      const f = await dia(unidadeId)
      return f.episodios.filter((e) => e.estado === 'presente').sort((a, b) => (a.hora_chegada ?? '').localeCompare(b.hora_chegada ?? ''))[0] ?? null
    }
    let r = await post<{ episodio_id: number } | undefined>('/fila/chamar-proximo', { circuito: 'normal' })
    r ??= await post<{ episodio_id: number } | undefined>('/fila/chamar-proximo', { circuito: 'rapido' })
    if (!r) return null
    return (await dia(unidadeId)).episodios.find((e) => e.id === r.episodio_id) ?? null
  },
  sala: (unidadeId: number) => get<EcraSala>(`/unidades/${unidadeId}/sala`),

  // Episódios
  episodio: async (id: number) => paraDetalhe(await get<DetalheApi>(`/episodios/${id}`)),
  actualizarEpisodio: async (
    id: number,
    dados: { estado?: EstadoEpisodio; prioridade?: Prioridade; notas?: string; motivo_confirmado?: string; destino?: string },
  ): Promise<void> => {
    if (dados.prioridade) return void (await post(`/episodios/${id}/prioridade`, { prioridade: dados.prioridade }))
    if (dados.estado === 'em_consulta') return void (await post(`/episodios/${id}/iniciar`))
    if (dados.estado === 'atendido') {
      if (!dados.motivo_confirmado) throw new ErroApi(422, 'Escolha o motivo confirmado antes de terminar a consulta.')
      return void (await post(`/episodios/${id}/concluir`, {
        motivo_confirmado: dados.motivo_confirmado,
        destino: dados.destino || null,
        notas: dados.notas?.trim() || null,
      }))
    }
    return naoDisponivel('Esta alteração')
  },
  /** A direcção pede ao enfermeiro que reveja o utente (AlertaUrgente com motivo "reavaliar"). */
  reavaliar: async (id: number) => void (await post(`/episodios/${id}/reavaliar`)),
  triagem: async (id: number, dados: DadosTriagem) =>
    paraResultadoTriagem(await post<RespostaTriagemApi>(`/episodios/${id}/triagem`, corpoTriagem(dados)), await tiposExame()),
  simularTriagem: async (id: number, dados: DadosTriagem) =>
    paraResultadoTriagem(await post<RespostaTriagemApi>(`/episodios/${id}/triagem/simular`, corpoTriagem(dados)), await tiposExame()),

  // Exames: o enfermeiro pede, o médico decide, o enfermeiro regista o resultado
  tiposExame,
  pedirExame: (episodioId: number, tipo: string) =>
    post<{ id: number }>('/exames', { episodio_id: episodioId, tipo, sugerido_pelo_sistema: true }),
  decidirExame: async (id: number, decisao: 'autorizado' | 'recusado') => {
    const r = await post<{ id: number; estado: EstadoExameApi; decidido_em: string | null }>(`/exames/${id}/decisao`, { autorizar: decisao === 'autorizado' })
    return { id: r.id, estado: ESTADO_EXAME[r.estado], decidido_em: r.decidido_em }
  },
  guardarResultado: (id: number, resultado: string) => post<unknown>(`/exames/${id}/resultado`, { resultado }),
  pedidosExame: async (unidadeId: number): Promise<PedidoExame[]> => {
    const lista = await get<(ExameApi & { senha: string; nome_utente: string; idade: number | null; prioridade: Prioridade | null; hora_estimada: string | null })[]>(`/unidades/${unidadeId}/exames`)
    return lista.map((p) => ({ ...paraExame(p), senha: p.senha, nome_utente: p.nome_utente, idade: p.idade, prioridade: p.prioridade, queixas: null, hora_prevista: p.hora_estimada }))
  },

  // Balcão
  /** Procura nos episódios de hoje da unidade de quem está no balcão. */
  procurarChegada: async (unidadeId: number, q: string) => {
    void unidadeId // o backend usa a unidade do token
    return (await get<DetalheApi[]>(`/chegadas/procurar${qs({ q })}`)).map(paraDetalhe)
  },
  /** Confirma a marcação de hoje pela senha; o grupo prioritário entra aqui (idoso é automático pela idade). */
  confirmarChegada: async (ep: EpisodioFila, grupo: GrupoPrioritario | null): Promise<EpisodioFila> => {
    const r = await post<{ episodio_id: number; senha: string; hora_chegada: string }>('/chegadas', { modo: 'senha', senha: ep.senha, grupo_prioritario: grupo })
    return { ...ep, estado: 'presente', hora_chegada: r.hora_chegada, especial: grupo !== null }
  },
  proximaSenha: (unidadeId: number) => get<{ senha: string }>(`/unidades/${unidadeId}/proxima-senha`),
  /** Registo sem marcação; com episodio_id, corrige os dados desse episódio. */
  registar: async (d: NovoRegisto): Promise<EpisodioFila & { codigo_acesso: string | null }> => {
    const grupo: GrupoPrioritario | null = d.gravida ? 'gravida' : d.deficiencia ? 'deficiencia' : d.idoso ? 'idoso' : null
    const tipo = DOCUMENTO[d.tipo_documento] ?? 'nenhum'
    const utente = {
      nome: d.nome.trim(),
      data_nascimento: d.data_nascimento || null,
      telefone: d.telefone.trim() || null,
      tipo_documento: tipo,
      numero_documento: tipo === 'nenhum' ? null : d.numero_documento.trim() || null,
    }
    if (d.episodio_id) {
      const corrigido = paraDetalhe(await post<DetalheApi>(`/episodios/${d.episodio_id}/utente`, { utente, grupo_prioritario: grupo }))
      return { ...corrigido, codigo_acesso: null }
    }
    const r = await post<{ episodio_id: number; senha: string; estado: EstadoEpisodioApi; origem: string; grupo_prioritario: string | null; hora_chegada: string; codigo_acesso: string | null }>('/chegadas', {
      modo: 'manual',
      grupo_prioritario: grupo,
      sinal_perigo: d.sinal_perigo,
      utente,
    })
    return {
      id: r.episodio_id,
      senha: r.senha,
      nome: d.nome.trim(),
      idade: null,
      estado: ESTADO_EPISODIO[r.estado],
      prioridade: null,
      com_marcacao: r.origem === 'marcado',
      especial: r.grupo_prioritario !== null,
      hora_marcada: null,
      hora_chegada: r.hora_chegada,
      triado_em: null,
      espera_min: 0,
      hora_limite: null,
      hora_prevista: null,
      posicao: null,
      exame: null,
      codigo_acesso: r.codigo_acesso,
    }
  },

  // Direcção: o painel de ontem (chegadas por hora e espera por etapa)
  painel: async (unidadeId: number): Promise<Painel> => {
    const hoje = await get<{ dia: string }>(`/painel/${unidadeId}`)
    const ontem = await get<{ chegadas_por_hora: Record<string, number>; espera_por_sector_min: Record<string, number | null> }>(`/painel/${unidadeId}${qs({ dia: diaAnterior(hoje.dia) })}`)
    const pedidos = await get<ExameApi[]>(`/unidades/${unidadeId}/exames`)
    const previsao = await get<{ chegadas_por_hora: Record<string, number>; semanas_usadas: number }>(`/painel/${unidadeId}/previsao`)
    return {
      previsao_hoje: porHora(previsao.chegadas_por_hora),
      previsao_semanas: previsao.semanas_usadas,
      exames_por_autorizar: pedidos.filter((p) => p.estado === 'pedido').length,
      chegadas_ontem: porHora(ontem.chegadas_por_hora),
      tempo_por_etapa: Object.entries(ontem.espera_por_sector_min).map(([etapa, minutos]) => ({ etapa: ETAPAS[etapa] ?? etapa, minutos: minutos ?? 0 })),
    }
  },
  /** Maquete do painel do Ministério (por agora aberto à direcção). */
  municipios: async (): Promise<PainelMunicipio[]> => (await get<{ municipios: PainelMunicipio[] }>('/painel/municipios')).municipios,
  profissionais: async (unidadeId: number) => (await get<ProfissionalApi[]>(`/unidades/${unidadeId}/profissionais`)).map(paraProfissional),
  /** Cria o médico, já activo. A palavra-passe temporária só vem nesta resposta: a direcção entrega-a. */
  cadastrarProfissional: async (d: NovoProfissional) => {
    const r = await post<{ profissional: ProfissionalApi; utilizador: string; palavra_passe_temporaria: string }>('/profissionais', {
      nome: d.nome.trim(),
      especialidade: d.especialidade.trim(),
      consultorio: d.consultorio.trim(),
    })
    return { ...paraProfissional(r.profissional), utilizador: r.utilizador, palavra_passe_temporaria: r.palavra_passe_temporaria }
  },
  /** No backend um profissional está activo ou não: "activo" conta para a previsão, os outros estados não. */
  estadoProfissional: async (id: number, estado: EstadoProfissional) =>
    paraProfissional(await post<ProfissionalApi>(`/profissionais/${id}/estado`, { activo: estado === 'activo' })),

  // Configuração
  configConsulta: () => get<ConfigConsulta>('/config/consulta'),

  // Utente
  unidades: async (filtro?: { urgencia?: boolean }) => {
    const lista = (await get<UnidadeApi[]>('/unidades')).map(paraUnidade)
    return filtro?.urgencia ? lista.filter((u) => u.urgencia_24h) : lista
  },
  unidade: async (id: number) => paraUnidade(await get<UnidadeApi>(`/unidades/${id}`)),
  /** Vagas livres de marcação, agrupadas por hora. */
  vagas: async (unidadeId: number, especialidade: string): Promise<{ data: string; vagas: Vaga[] }> => {
    const livres = (await get<{ id: number; unidade_id: number; inicio: string }[]>(`/vagas${qs({ especialidade })}`)).filter((v) => v.unidade_id === unidadeId)
    const porHora = new Map<string, { id: number; inicio: string; livres: number }>()
    for (const v of livres) {
      const h = porHora.get(v.inicio)
      if (h) h.livres += 1
      else porHora.set(v.inicio, { id: v.id, inicio: v.inicio, livres: 1 })
    }
    const horas = [...porHora.values()].sort((a, b) => a.inicio.localeCompare(b.inicio))
    const mais = Math.max(0, ...horas.map((h) => h.livres))
    return {
      data: horas[0]?.inicio ?? new Date().toISOString(),
      vagas: horas.map((h) => ({ ...h, menos_gente: horas.length > 1 && h.livres === mais })),
    }
  },
  marcar: async (d: { vaga_id: number; nome: string; telefone: string; idade: number | null; sintomas: string[]; para_outra_pessoa: boolean }): Promise<Marcacao> => {
    const r = await post<{ codigo_acesso: string; senha: string; hora_marcada: string }>('/marcacoes', {
      vaga_id: d.vaga_id,
      canal: 'web',
      utente: { nome: d.nome.trim(), telefone: d.telefone.trim() || null },
    })
    return { codigo_acesso: r.codigo_acesso, senha: r.senha, hora_marcada: r.hora_marcada }
  },
  estadoUtente: async (codigo: string): Promise<EstadoUtente> => {
    const r = await get<{
      senha: string
      estado: EstadoEpisodioApi
      circuito: string
      posicao: number | null
      hora_estimada: string | null
      consultorio: string | null
      unidade_id: number
      unidade_nome: string
      hora_marcada: string | null
      hora_chegada: string | null
      hora_chamada: string | null
      exame: { tipo: string; nome: string; estado: EstadoExameApi } | null
    }>(`/episodios/acesso/${encodeURIComponent(codigo)}`)
    const estado = r.circuito === 'rapido' && r.estado === 'presente' ? 'triado' : ESTADO_EPISODIO[r.estado]
    return {
      senha: r.senha,
      unidade_id: r.unidade_id,
      unidade_nome: r.unidade_nome,
      estado,
      posicao: r.posicao,
      // Antes de chegar ainda não há previsão: a hora que conta é a marcada.
      hora_prevista: r.hora_estimada ?? (estado === 'marcado' ? r.hora_marcada : null),
      consultorio: r.consultorio,
      exame: r.exame
        ? { id: 0, episodio_id: 0, tipo: r.exame.tipo, nome: r.exame.nome, duracao_min: 0, estado: ESTADO_EXAME[r.exame.estado] }
        : null,
      percurso: percurso({ estado, hora_marcada: r.hora_marcada, hora_chegada: r.hora_chegada, hora_chamada: r.hora_chamada, hora_estimada: r.hora_estimada }),
    }
  },
  /** O enfermeiro recebe o aviso (só a senha). Repetir dentro de 10 min não volta a tocar. */
  sintoMePior: async (codigo: string) => void (await post(`/episodios/acesso/${encodeURIComponent(codigo)}/pior`)),
  desistir: async (codigo: string) => void (await post(`/episodios/acesso/${encodeURIComponent(codigo)}/desistir`)),
  /** A avaliação é anónima: os pontos a melhorar vão no comentário. */
  avaliar: async (d: { codigo_acesso: string; nota: number; melhorar: string[]; comentario: string }) => {
    const partes = [d.melhorar.length ? `A melhorar: ${d.melhorar.join(', ')}.` : '', d.comentario].filter(Boolean)
    await post('/avaliacoes', { codigo_acesso: d.codigo_acesso, nota: d.nota, comentario: partes.join(' ').slice(0, 500) || null })
  },

  // Demonstração
  reiniciarDemo: () => post<void>('/demo/reiniciar'),
}

/**
 * URL do WebSocket, pelo mesmo proxy que a API.
 * canal "fila": hospital (leva o token da sessão). "sala": ecrã da sala e página do utente.
 */
export function urlCanal(canal: 'fila' | 'sala', unidadeId: number) {
  const base = BASE.startsWith('http') ? BASE.replace(/^http/, 'ws') : `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${BASE}`
  const token = canal === 'fila' ? lerSessao()?.token : null
  return `${base}/ws/${canal}/${unidadeId}${token ? `?token=${encodeURIComponent(token)}` : ''}`
}
