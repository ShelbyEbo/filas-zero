import { useState } from 'react'
import { useNavigate } from 'react-router'
import { Calendario, Flutuar, Temperatura } from '../../components/ilustracoes/Ilustracoes'
import LayoutUtente from '../../components/LayoutUtente'
import { Caixa, Campo, Opcao } from '../../components/ui'
import { cx } from '../../lib/cx'
import { SINTOMAS, TEXTO_SINAIS_PERIGO } from '../../lib/vocabulario'

export interface PassoUm {
  paraOutra: boolean
  idade: number | null
  sintomas: string[]
}

export const CHAVE_PASSO_UM = 'fz.marcar'

export function IlustracaoMarcar({ dia, mes, legenda }: { dia: number; mes: string; legenda: string }) {
  return (
    <div className="relative h-56 w-64">
      <Flutuar className="absolute top-0 left-0 w-40 -rotate-6" atraso={0.6}>
        <Temperatura className="w-full" />
      </Flutuar>
      <Flutuar className="absolute right-0 bottom-0 rotate-3">
        <Calendario dia={dia} mes={mes} legenda={legenda} />
      </Flutuar>
    </div>
  )
}

export default function Marcar() {
  const navegar = useNavigate()
  const guardado = (() => {
    try {
      return JSON.parse(sessionStorage.getItem(CHAVE_PASSO_UM) ?? 'null') as PassoUm | null
    } catch {
      return null
    }
  })()
  const [paraOutra, setParaOutra] = useState(guardado?.paraOutra ?? false)
  const [idade, setIdade] = useState(guardado?.idade?.toString() ?? '')
  const [sintomas, setSintomas] = useState<string[]>(guardado?.sintomas ?? [])
  const [hoje] = useState(() => new Date())
  const [aviso, setAviso] = useState(false)

  const seguir = () => {
    if (!idade.trim() || sintomas.length === 0) {
      setAviso(true)
      return
    }
    const dados: PassoUm = { paraOutra, idade: Number(idade), sintomas }
    sessionStorage.setItem(CHAVE_PASSO_UM, JSON.stringify(dados))
    navegar('/marcar/hora')
  }

  return (
    <LayoutUtente
      titulo="Marcar consulta"
      subtitulo="Passo 1 de 2. Demora cerca de um minuto."
      ilustracao={<IlustracaoMarcar dia={hoje.getDate()} mes={hoje.toLocaleDateString('pt-PT', { month: 'long' }).replace(/^./, (c) => c.toUpperCase())} legenda="Hoje" />}
    >
      <h2 className="text-[28px]">O que sente?</h2>
      <div className="mt-4 grid grid-cols-2 gap-3">
        <Opcao activa={!paraOutra} onClick={() => setParaOutra(false)}>
          Para mim
        </Opcao>
        <Opcao activa={paraOutra} onClick={() => setParaOutra(true)}>
          Para outra pessoa
        </Opcao>
      </div>
      <Campo className="mt-4" rotulo={paraOutra ? 'Idade da pessoa' : 'Idade'} inputMode="numeric" value={idade} onChange={(e) => setIdade(e.target.value.replace(/\D/g, '').slice(0, 3))} />

      <h3 className="mt-5 text-[15px] font-semibold">Sintomas</h3>
      <div className="mt-2 grid grid-cols-2 gap-3">
        {SINTOMAS.map((s) => (
          <Caixa
            key={s.id}
            rotulo={s.nome}
            checked={sintomas.includes(s.id)}
            onChange={(e) => setSintomas((x) => (e.target.checked ? [...x, s.id] : x.filter((y) => y !== s.id)))}
          />
        ))}
      </div>
      {aviso && (!idade || sintomas.length === 0) && <p className="mt-3 text-sm text-erro">Indique a idade e pelo menos um sintoma.</p>}

      <div className="mt-6 rounded-[6px] border border-tinta/70 bg-white p-4">
        <h3 className="text-[15px] font-semibold">Tem algum destes sinais agora?</h3>
        <p className="mt-1 text-sm">{TEXTO_SINAIS_PERIGO}</p>
        <div className="mt-3 grid grid-cols-2 gap-3">
          <button onClick={seguir} className="h-10 rounded-[4px] bg-tinta text-sm font-semibold text-white transition hover:bg-aco active:scale-[.97]">
            Não
          </button>
          <button
            onClick={() => navegar('/urgencia')}
            className={cx('h-10 rounded-[4px] border border-erro/50 bg-white text-sm font-semibold text-erro transition hover:bg-erro hover:text-white active:scale-[.97]')}
          >
            Sim
          </button>
        </div>
      </div>
    </LayoutUtente>
  )
}
