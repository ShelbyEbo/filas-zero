// Identificadores partilhados com a API (config/sinais_perigo.json e config/exames.json).

export const SINAIS_PERIGO = [
  { id: 'falta_de_ar', nome: 'Falta de ar' },
  { id: 'convulsao', nome: 'Convulsão' },
  { id: 'desmaio', nome: 'Desmaio' },
  { id: 'dor_no_peito', nome: 'Dor no peito' },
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

export const DOCUMENTOS = ['BI', 'Cédula', 'Passaporte', 'Sem documento']

/** Intervalos para as barras dos sinais vitais: [mínimo, normal de, normal até, máximo]. */
export const SINAIS_VITAIS = {
  temperatura: { nome: 'Temperatura', unidade: '°C', escala: [34, 36, 37.5, 42] },
  oxigenio: { nome: 'Oxigénio', unidade: '%', escala: [80, 95, 100, 100] },
  pulso: { nome: 'Pulso', unidade: 'bpm', escala: [40, 60, 100, 160] },
} as const

export const ESTADOS_PROFISSIONAL = {
  activo: 'Activo',
  noutro_servico: 'Noutro serviço',
  em_pausa: 'Em pausa',
  convite_enviado: 'Convite enviado',
} as const
