import { useState, type CSSProperties, type FormEvent } from 'react'
import { INICIO, ecra, responder, type Estado } from './conversa'

const TINTA = '#16222A'
const PETROLEO = '#16222A'
const VERDE = '#3A4E59'
const PALIDO = '#EAF0F2'

const telefone: CSSProperties = {
  width: 320, height: 560, display: 'flex', flexDirection: 'column', boxSizing: 'border-box',
  border: `8px solid ${TINTA}`, borderRadius: 24, overflow: 'hidden',
  background: '#fff', color: TINTA, fontFamily: 'system-ui, sans-serif', fontSize: 15, textAlign: 'left',
}
const botao: CSSProperties = {
  padding: '11px 12px', border: 'none', borderRadius: 6, background: PETROLEO, color: '#fff',
  fontSize: 15, cursor: 'pointer',
}
const campo: CSSProperties = {
  flex: 1, minWidth: 0, padding: 10, fontSize: 16, border: `1.5px solid ${PETROLEO}`, borderRadius: 6,
  background: '#fff', color: TINTA,
}

// ---------- Conversa por mensagens (representa o WhatsApp) ----------
interface Mensagem { de: 'sistema' | 'utente'; texto: string }

export function SimuladorWhatsApp() {
  const [estado, setEstado] = useState<Estado>(INICIO)
  const [mensagens, setMensagens] = useState<Mensagem[]>([{ de: 'sistema', texto: ecra(INICIO).texto }])
  const { opcoes } = ecra(estado)

  function escolher(i: number) {
    const novo = responder(estado, String(i + 1))
    setMensagens([...mensagens, { de: 'utente', texto: opcoes[i] }, { de: 'sistema', texto: ecra(novo).texto }])
    setEstado(novo)
  }
  function recomecar() {
    setEstado(INICIO)
    setMensagens([{ de: 'sistema', texto: ecra(INICIO).texto }])
  }

  return (
    <div style={telefone}>
      <div style={{ background: VERDE, color: '#fff', padding: 14, fontWeight: 700 }}>Kura · mensagens</div>
      {/* column-reverse mantém a última mensagem sempre visível */}
      <div style={{ flex: 1, overflowY: 'auto', background: PALIDO, padding: 12, display: 'flex', flexDirection: 'column-reverse', gap: 8 }}>
        {[...mensagens].reverse().map((m, i) => (
          <div key={mensagens.length - i} style={{
            alignSelf: m.de === 'utente' ? 'flex-end' : 'flex-start', maxWidth: '82%', padding: '9px 12px', borderRadius: 8,
            background: m.de === 'utente' ? VERDE : '#fff', color: m.de === 'utente' ? '#fff' : TINTA,
          }}>{m.texto}</div>
        ))}
      </div>
      <div style={{ padding: 10, display: 'grid', gap: 6 }}>
        {opcoes.map((o, i) => <button key={o} style={botao} onClick={() => escolher(i)}>{o}</button>)}
        {opcoes.length === 0 && <button style={botao} onClick={recomecar}>Recomeçar</button>}
      </div>
    </div>
  )
}

// ---------- USSD ----------
// Sem acentos: no USSD real, os acentos reduzem o número de letras por ecrã.
export function textoUSSD(e: Estado) {
  const { texto, opcoes } = ecra(e)
  return [texto, ...opcoes.map((o, i) => `${i + 1}. ${o}`)].join('\n').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
}

export function SimuladorUSSD() {
  const [estado, setEstado] = useState<Estado | null>(null) // null = ainda a marcar o código
  const [valor, setValor] = useState('')
  const [erro, setErro] = useState('')

  function enviar(ev: FormEvent) {
    ev.preventDefault()
    if (estado === null) {
      if (valor.trim() === '*123#') { setEstado(INICIO); setErro('') }
      else setErro('Para a demonstração, marque *123#')
    } else {
      const novo = responder(estado, valor)
      setErro(novo === estado ? 'Opcao invalida. Escreva so o numero.' : '')
      setEstado(novo)
    }
    setValor('')
  }
  const terminou = estado?.passo === 'fim'

  return (
    <div style={telefone}>
      <div style={{ background: TINTA, color: '#fff', padding: 14, fontWeight: 700 }}>USSD · sem internet</div>
      <div style={{ flex: 1, padding: 16, whiteSpace: 'pre-line', fontFamily: 'ui-monospace, monospace', fontSize: 16, lineHeight: 1.5 }}>
        {estado === null ? 'Marque *123#\n(código de demonstração)' : textoUSSD(estado)}
        {erro && <p role="alert" style={{ color: '#C8102E' }}>{erro}</p>}
      </div>
      {terminou
        ? <button style={{ ...botao, margin: 10 }} onClick={() => { setEstado(null); setErro('') }}>Fechar</button>
        : (
          <form onSubmit={enviar} style={{ display: 'flex', gap: 6, padding: 10 }}>
            <input aria-label="Resposta USSD" value={valor} onChange={(e) => setValor(e.target.value)} style={campo} />
            <button style={botao}>Enviar</button>
          </form>
        )}
    </div>
  )
}

export default function Simuladores() {
  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 24, justifyContent: 'center', padding: 24 }}>
      <SimuladorWhatsApp />
      <SimuladorUSSD />
    </div>
  )
}
