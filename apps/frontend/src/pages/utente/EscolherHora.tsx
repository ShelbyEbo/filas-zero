import { AnimatePresence, motion } from 'motion/react'
import { CalendarX } from 'lucide-react'
import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { api } from '../../api/client'
import LayoutUtente from '../../components/LayoutUtente'
import { Botao, Campo, ErroBloco, Esqueleto, Seleccao, Vazio } from '../../components/ui'
import { cx } from '../../lib/cx'
import { mensagemErro, useCarregar } from '../../hooks/useFila'
import { hora } from '../../lib/formato'
import { guardarCodigo } from '../../lib/navegacao'
import { nomeEspecialidade } from '../../lib/vocabulario'
import { CHAVE_PASSO_UM, IlustracaoMarcar, type PassoUm } from './Marcar'

const tituloDia = (iso: string) => {
  const d = new Date(iso)
  const t = d.toLocaleDateString('pt-PT', { weekday: 'long', day: 'numeric', month: 'long' })
  return t.replace(/^./, (c) => c.toUpperCase()).replace(/de (\p{L})/u, (_, c: string) => `de ${c.toUpperCase()}`)
}

export default function EscolherHora() {
  const navegar = useNavigate()
  const [passoUm] = useState<PassoUm | null>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(CHAVE_PASSO_UM) ?? 'null')
    } catch {
      return null
    }
  })
  const unidades = useCarregar('unidades', () => api.unidades())
  const [unidadeId, setUnidadeId] = useState<number | null>(null)
  const [servico, setServico] = useState<string | null>(null)
  const [vagaId, setVagaId] = useState<number | null>(null)
  const [nome, setNome] = useState('')
  const [telefone, setTelefone] = useState('')
  const [aConfirmar, setAConfirmar] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  const unidade = unidades.dados?.find((u) => u.id === unidadeId) ?? unidades.dados?.[0] ?? null
  const especialidade = servico ?? unidade?.especialidades?.[0] ?? ''
  const vagas = useCarregar(unidade && especialidade ? `vagas:${unidade.id}:${especialidade}` : null, () => api.vagas(unidade!.id, especialidade))
  const vaga = vagas.dados?.vagas.find((v) => v.id === vagaId) ?? null

  if (!passoUm) return <Navigate to="/marcar" replace />

  const confirmar = async () => {
    if (!vaga || !nome.trim()) return
    setAConfirmar(true)
    setErro(null)
    try {
      const m = await api.marcar({ vaga_id: vaga.id, nome, telefone, idade: passoUm.idade, sintomas: passoUm.sintomas, para_outra_pessoa: passoUm.paraOutra })
      guardarCodigo(m.codigo_acesso)
      sessionStorage.removeItem(CHAVE_PASSO_UM)
      navegar(`/senha/${m.codigo_acesso}`)
    } catch (e) {
      // Duas pessoas na mesma vaga: a API aceita a primeira e a lista é recarregada.
      setErro(mensagemErro(e))
      setVagaId(null)
      vagas.recarregar()
    } finally {
      setAConfirmar(false)
    }
  }

  const dia = vaga ? new Date(vaga.inicio) : vagas.dados ? new Date(vagas.dados.data) : null

  return (
    <LayoutUtente
      titulo="Escolher a hora"
      subtitulo="Passo 2 de 2. As horas com menos gente aparecem assinaladas."
      ilustracao={
        dia && (
          <IlustracaoMarcar
            dia={dia.getDate()}
            mes={dia.toLocaleDateString('pt-PT', { month: 'long' }).replace(/^./, (c) => c.toUpperCase())}
            legenda={`${dia.toLocaleDateString('pt-PT', { weekday: 'long' }).split('-')[0].replace(/^./, (c) => c.toUpperCase())}${vaga ? `, ${hora(vaga.inicio)}` : ''}`}
          />
        )
      }
    >
      <h2 className="text-[28px]">Quando quer vir?</h2>

      {unidades.erro ? (
        <div className="mt-4">
          <ErroBloco mensagem={unidades.erro} aoTentar={unidades.recarregar} />
        </div>
      ) : !unidades.dados ? (
        <Esqueleto className="mt-4" linhas={3} />
      ) : (
        <>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <Seleccao
              rotulo="Serviço"
              value={especialidade}
              onChange={(e) => {
                setServico(e.target.value)
                setVagaId(null)
              }}
            >
              {unidade?.especialidades?.map((s) => (
                <option key={s} value={s}>
                  {nomeEspecialidade(s)}
                </option>
              ))}
            </Seleccao>
            <Seleccao
              rotulo="Unidade"
              value={unidade?.id ?? ''}
              onChange={(e) => {
                setUnidadeId(Number(e.target.value))
                setServico(null)
                setVagaId(null)
              }}
            >
              {unidades.dados.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.nome}
                  {u.distancia_km != null ? `, ${u.distancia_km.toLocaleString('pt-PT')} km` : ''}
                </option>
              ))}
            </Seleccao>
          </div>

          {vagas.erro ? (
            <div className="mt-4">
              <ErroBloco mensagem={vagas.erro} aoTentar={vagas.recarregar} />
            </div>
          ) : !vagas.dados ? (
            <Esqueleto className="mt-5" linhas={2} />
          ) : vagas.dados.vagas.length === 0 ? (
            <Vazio icone={CalendarX}>Não há vagas livres neste serviço. Experimente outra unidade.</Vazio>
          ) : (
            <>
              <h3 className="mt-5 text-[15px] font-semibold">{tituloDia(vagas.dados.data)}</h3>
              <div className="mt-2 grid grid-cols-3 gap-2">
                {vagas.dados.vagas.map((v, i) => (
                  <motion.button
                    key={v.id}
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: i * 0.03 }}
                    whileTap={{ scale: 0.95 }}
                    aria-pressed={vagaId === v.id}
                    onClick={() => setVagaId(v.id)}
                    className={cx(
                      'rounded-[4px] border px-3 py-2 text-left transition',
                      vagaId === v.id ? 'border-tinta bg-seleccao ring-1 ring-tinta' : 'border-linha bg-white hover:border-suave',
                    )}
                  >
                    <div className="text-sm font-semibold">{hora(v.inicio)}</div>
                    <div className={cx('text-xs', v.menos_gente ? 'text-verde' : 'text-suave')}>{v.menos_gente ? 'Menos gente' : `${v.livres} ${v.livres === 1 ? 'vaga' : 'vagas'}`}</div>
                  </motion.button>
                ))}
              </div>
            </>
          )}

          <Campo className="mt-5" rotulo={passoUm.paraOutra ? 'Nome da pessoa' : 'O seu nome'} autoComplete="name" value={nome} onChange={(e) => setNome(e.target.value)} />
          <Campo className="mt-3" rotulo="Telefone, para receber a senha por SMS" type="tel" inputMode="tel" value={telefone} onChange={(e) => setTelefone(e.target.value)} />

          <AnimatePresence>
            {erro && (
              <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="mt-3 text-sm text-erro" role="alert">
                {erro}
              </motion.p>
            )}
          </AnimatePresence>

          <Botao className="mt-4 w-full" disabled={!vaga || !nome.trim()} carregando={aConfirmar} onClick={confirmar}>
            {!vaga ? 'Escolha uma hora' : !nome.trim() ? 'Indique o nome' : `Confirmar às ${hora(vaga.inicio)}`}
          </Botao>
          {passoUm.sintomas.includes('febre') && <p className="mt-4 text-sm text-suave">Com febre, não espere até amanhã se piorar: vá à urgência.</p>}
        </>
      )}
    </LayoutUtente>
  )
}
