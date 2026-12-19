// Contrato com a API (FastAPI). As horas chegam em ISO 8601 com fuso.
// Ver API.md na pasta do frontend para a lista de rotas.

export type Prioridade = 'vermelho' | 'laranja' | 'amarelo' | 'verde' | 'azul'

export type EstadoEpisodio =
  | 'marcado'
  | 'presente'
  | 'triado'
  | 'chamado'
  | 'em_consulta'
  | 'atendido'
  | 'faltou'
  | 'desistiu'

export type Papel = 'balcao' | 'enfermeiro' | 'medico' | 'direccao'

export type EstadoExame = 'pedido' | 'autorizado' | 'recusado' | 'pronto' | 'expirado'

export type EstadoProfissional = 'activo' | 'noutro_servico' | 'em_pausa' | 'convite_enviado'

export interface Unidade {
  id: number
  nome: string
  municipio?: string | null
  nivel?: number // 1 posto, 2 centro de saúde, 3 hospital
  nivel_nome?: string | null
  /** Módulos do nível da unidade (config/perfis_unidade.yaml). */
  modulos?: { marcacao: boolean; exames: boolean; dar_tempo: boolean }
  distancia_km?: number | null
  urgencia_24h?: boolean
  especialidades?: string[]
  consultorios?: string[]
}

export interface Profissional {
  id: number
  unidade_id: number
  nome: string
  papel: Papel
  especialidade?: string | null
  consultorio?: string | null
  horario_inicio?: string | null // "08:00"
  horario_fim?: string | null
  estado: EstadoProfissional
  pausa_ate?: string | null
  disponivel_desde?: string | null
  numero_ordem?: string | null
  telefone?: string | null
  email?: string | null
  pode_autorizar?: boolean
  conta_previsao?: boolean
}

export interface Sessao {
  token: string
  profissional: Profissional
}

export interface TipoExame {
  tipo: string // "malaria"
  nome: string // "Teste de malária"
  duracao_min: number
  margem_min: number
}

export interface Exame {
  id: number
  episodio_id: number
  tipo: string
  nome: string
  duracao_min: number
  estado: EstadoExame
  pedido_por_nome?: string | null
  pedido_em?: string | null
  decidido_por_nome?: string | null
  decidido_em?: string | null
  autorizar_ate?: string | null
  resultado?: string | null
  resultado_em?: string | null
  resultado_previsto?: string | null
}

/** Pedido de exame como o médico o vê na página Pedidos. */
export interface PedidoExame extends Exame {
  senha: string
  nome_utente: string
  idade: number | null
  prioridade: Prioridade | null
  queixas?: string | null
  hora_prevista?: string | null
}

/** "Dá tempo": devolvida pela triagem quando minutos até à consulta >= duração + margem. */
export interface Sugestao {
  tipo: string
  nome: string
  duracao_min: number
  margem_min: number
  minutos_ate_consulta: number
  resultado_as: string
  consulta_as: string
  autorizar_ate: string
}

export interface EpisodioFila {
  id: number
  senha: string
  nome: string
  idade: number | null
  estado: EstadoEpisodio
  prioridade: Prioridade | null
  com_marcacao: boolean
  especial: boolean
  hora_marcada: string | null
  hora_chegada: string | null
  triado_em: string | null
  espera_min: number | null
  hora_limite: string | null
  hora_prevista: string | null
  posicao: number | null
  queixas?: string | null
  exame: Exame | null
  medico_id?: number | null
  medico_nome?: string | null
  consultorio?: string | null
  chamado_em?: string | null
  atendido_em?: string | null
  /** Aviso ao enfermeiro até à próxima triagem. */
  aviso?: MotivoAviso | null
}

export type MotivoAviso = 'sinal_perigo' | 'piorou' | 'reavaliar'

export interface Fila {
  unidade: Unidade
  agora: string
  medicos_activos: number
  episodios: EpisodioFila[]
}

export interface Triagem {
  prioridade: Prioridade
  sinais_perigo: string[]
  temperatura: number | null
  oxigenio: number | null
  pulso: number | null
  peso: number | null
  enfermeiro_nome?: string | null
  criada_em?: string | null
}

export interface EpisodioDetalhe extends EpisodioFila {
  triagem: Triagem | null
  exames: Exame[]
  tipo_documento?: string | null
  acompanhante?: string | null
  telefone?: string | null
  data_nascimento?: string | null // "1979-03-14"
}

export interface ResultadoTriagem {
  posicao: number
  hora_prevista: string
  hora_limite: string | null
  sugestao: Sugestao | null
}

export interface Vaga {
  id: number
  inicio: string
  livres: number
  menos_gente: boolean
}

export interface Marcacao {
  codigo_acesso: string
  senha: string
  hora_marcada: string
}

export interface PassoPercurso {
  etapa: string
  descricao: string
  hora: string | null
  estado: 'feito' | 'agora' | 'por_fazer'
}

/** O que o utente vê pela sua ligação (codigo_acesso). Nunca o nome. */
export interface EstadoUtente {
  senha: string
  unidade_id: number
  unidade_nome: string
  estado: EstadoEpisodio
  posicao: number | null
  hora_prevista: string | null
  consultorio: string | null
  exame: Exame | null
  percurso: PassoPercurso[]
}

export interface Chamada {
  senha: string
  consultorio: string
  chamado_em: string
}

export interface EcraSala {
  agora: string
  actual: Chamada | null
  anteriores: Chamada[]
  a_seguir: string[]
}

export interface Painel {
  exames_por_autorizar: number
  chegadas_ontem: { hora: number; total: number }[]
  tempo_por_etapa: { etapa: string; minutos: number }[]
  /** Média do mesmo dia da semana nas últimas semanas (0 semanas: sem histórico). */
  previsao_hoje: { hora: number; total: number }[]
  previsao_semanas: number
}

/** Maquete do painel do Ministério: só totais por município. */
export interface PainelMunicipio {
  municipio: string
  unidades: { id: number; nome: string; nivel: number }[]
  chegadas: number
  concluidos: number
  desistencias: number
  faltas: number
  espera_media_medico_min: number | null
  dentro_do_tempo_alvo_pct: number | null
  por_motivo: { motivo: string; total: number | null; oculto: boolean }[]
}

export interface ConfigConsulta {
  motivos: { codigo: string; nome: string }[] // config/motivos.json
  destinos: { codigo: string; nome: string }[] // config/destinos.json
}

export type EventoTempoReal =
  | { tipo: 'FilaActualizada'; dados?: { unidade_id: number } }
  | { tipo: 'UtenteChamado'; dados: { episodio_id: number; senha: string; consultorio: string } }
  // Sem motivo: triagem vermelha ou laranja. Com motivo: aviso ao enfermeiro.
  | { tipo: 'AlertaUrgente'; dados: { episodio_id: number; senha: string; prioridade: Prioridade | null; motivo?: MotivoAviso } }
  | {
      // O resultado não vai no evento: o médico vê-o na ficha.
      tipo: 'ResultadoPronto'
      dados: { episodio_id: number; exame_id: number; senha: string; tipo: string }
    }
