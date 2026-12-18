// O "cérebro" da conversa. O WhatsApp e o USSD usam os dois esta mesma função.
// Exemplo: responder(INICIO, '1') -> guarda "Adulto" e devolve a pergunta seguinte.

export type Passo = 'quem' | 'perigo' | 'febre' | 'servico' | 'vaga' | 'fim'

export interface Estado {
  passo: Passo
  quem?: string
  febre?: boolean
  servico?: string
  vaga?: string
  senha?: string
  urgente?: boolean
}

export const INICIO: Estado = { passo: 'quem' }

// Dados fictícios. Mais tarde, troca por fetch('/api/vagas') e POST '/api/marcacoes'.
const SERVICOS = ['Clínica geral', 'Pediatria', 'Ginecologia']
const VAGAS = ['Unidade A, 09:20', 'Unidade A, 10:40', 'Unidade B, 11:00']

// O que aparece no ecrã em cada passo
export function ecra(e: Estado): { texto: string; opcoes: string[] } {
  switch (e.passo) {
    case 'quem':
      return { texto: 'Kura. Para quem é a consulta?', opcoes: ['Adulto', 'Criança'] }
    case 'perigo':
      return {
        texto: 'Tem falta de ar, convulsão, desmaio, dor no peito ou muito sangue?',
        opcoes: ['Sim', 'Não'],
      }
    case 'febre':
      return { texto: 'Tem ou teve febre nos últimos dias?', opcoes: ['Sim', 'Não'] }
    case 'servico':
      return { texto: 'Que serviço precisa?', opcoes: SERVICOS }
    case 'vaga':
      return { texto: 'Vagas de hoje:', opcoes: VAGAS }
    case 'fim':
      if (e.urgente)
        return { texto: 'URGENTE. Vá já à urgência mais próxima. Não espere por marcação.', opcoes: [] }
      return {
        texto:
          `Marcado! Senha ${e.senha}. ${e.vaga}. Leve o BI, se tiver.` +
          (e.febre ? ' Diga na triagem que tem febre. Se piorar, vá já à urgência.' : ' Se piorar, vá já à urgência.'),
        opcoes: [],
      }
  }
}

// Recebe o estado actual e o número escolhido; devolve o estado seguinte
export function responder(e: Estado, resposta: string): Estado {
  const n = Number(resposta.trim())
  const { opcoes } = ecra(e)
  if (!Number.isInteger(n) || n < 1 || n > opcoes.length) return e // resposta inválida: repete a pergunta

  const escolha = opcoes[n - 1]
  switch (e.passo) {
    case 'quem':
      return { ...e, passo: 'perigo', quem: escolha }
    case 'perigo':
      return n === 1 ? { ...e, passo: 'fim', urgente: true } : { ...e, passo: 'febre' }
    case 'febre':
      return { ...e, passo: 'servico', febre: n === 1 }
    case 'servico':
      return { ...e, passo: 'vaga', servico: escolha }
    case 'vaga':
      return { ...e, passo: 'fim', vaga: escolha, senha: 'A' + (100 + Math.floor(Math.random() * 900)) }
    default:
      return e
  }
}
