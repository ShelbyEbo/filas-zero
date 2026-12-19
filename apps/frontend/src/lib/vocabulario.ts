// Identificadores partilhados com a API (config/sinais_perigo.json e config/exames.json).

// Os id são os códigos de apps/backend/config/sinais_perigo.json.
export const SINAIS_PERIGO = [
  { id: 'dificuldade_respirar', nome: 'Falta de ar' },
  { id: 'convulsao', nome: 'Convulsão' },
  { id: 'inconsciente', nome: 'Desmaio' },
  { id: 'dor_peito', nome: 'Dor no peito' },
  { id: 'hemorragia', nome: 'Hemorragia' },
]

export const TEXTO_SINAIS_PERIGO = 'Falta de ar, convulsão, desmaio, dor no peito ou hemorragia.'

export const SINTOMAS = [
  { id: 'febre', nome: 'Febre' },
  { id: 'dor_de_cabeca', nome: 'Dor de cabeça' },
  { id: 'tosse', nome: 'Tosse' },
  { id: 'diarreia', nome: 'Diarreia' },
  { id: 'vomitos', nome: 'Vómitos' },
  { id: 'rotina', nome: 'Consulta de rotina' },
]

export const MELHORAR = [
  { id: 'tempo_espera', nome: 'Tempo de espera' },
  { id: 'informacao', nome: 'Informação recebida' },
  { id: 'simpatia', nome: 'Simpatia' },
  { id: 'limpeza', nome: 'Limpeza' },
]

export const NOTAS = ['Muito mau', 'Mau', 'Razoável', 'Bom', 'Muito bom']

export const DOCUMENTOS = ['BI', 'Cédula', 'Sem documento']

/** Intervalos para as barras dos sinais vitais: [mínimo, normal de, normal até, máximo]. */
export const SINAIS_VITAIS = {
  temperatura: { nome: 'Temperatura', unidade: '°C', escala: [34, 36, 37.5, 42] },
  oxigenio: { nome: 'Oxigénio', unidade: '%', escala: [80, 95, 100, 100] },
  pulso: { nome: 'Pulso', unidade: 'bpm', escala: [40, 60, 100, 160] },
} as const

/** Especialidades do backend (clinica_geral) com nome para mostrar. */
const ESPECIALIDADES: Record<string, string> = {
  clinica_geral: 'Clínica geral',
  pediatria: 'Pediatria',
  ginecologia: 'Ginecologia',
  medicina_interna: 'Medicina interna',
  resultados: 'Resultados',
  receitas: 'Receitas',
  vacinacao: 'Vacinação',
}
export const nomeEspecialidade = (codigo: string) => ESPECIALIDADES[codigo] ?? codigo.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase())

export const GRUPOS_PRIORITARIOS = [
  { id: 'gravida', nome: 'Grávida' },
  { id: 'idoso', nome: 'Idoso' },
  { id: 'deficiencia', nome: 'Pessoa com deficiência' },
  { id: 'crianca_colo', nome: 'Criança de colo' },
] as const

export const ESTADOS_PROFISSIONAL = {
  activo: 'Activo',
  noutro_servico: 'Noutro serviço',
  em_pausa: 'Em pausa',
  convite_enviado: 'Convite enviado',
} as const
