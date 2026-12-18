import { AnimatePresence, motion } from 'motion/react'
import { BellRing, CircleCheck, Ticket } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router'
import { api } from '../../api/client'
import { Bilhete, Flutuar, TesteRapido } from '../../components/ilustracoes/Ilustracoes'
import LayoutUtente from '../../components/LayoutUtente'
import { Botao, Campo, Cartao, ErroBloco, Esqueleto, TituloCartao } from '../../components/ui'
import { cx } from '../../lib/cx'
import { mensagemErro, useCanal, useCarregar } from '../../hooks/useFila'
import { hora, ordinal } from '../../lib/formato'
import { guardarCodigo, lerCodigo } from '../../lib/navegacao'
import type { EstadoUtente, Exame } from '../../types'

export default function MinhaSenha() {
  const { codigo } = useParams()
  const guardado = lerCodigo()
  if (!codigo && guardado) return <Navigate to={`/senha/${guardado}`} replace />
  if (!codigo) return <SemCodigo />
  return <Senha codigo={codigo} />
}

function SemCodigo() {
  const navegar = useNavigate()
  const [c, setC] = useState('')
  const ir = (e: FormEvent) => {
    e.preventDefault()
    if (c.trim()) navegar(`/senha/${c.trim()}`)
  }
  return (
    <LayoutUtente titulo="A sua senha" subtitulo="Use a ligação que recebeu por SMS.">
      <form onSubmit={ir} className="space-y-3">
        <p className="text-sm">Abra a ligação da mensagem que recebeu ao marcar ou no balcão. Também pode colar aqui o código que vem no fim da ligação.</p>
        <Campo rotulo="Código" value={c} onChange={(e) => setC(e.target.value)} autoComplete="off" />
        <Botao type="submit" className="w-full">
          Ver a minha senha
        </Botao>
        <p className="text-sm text-suave">
          Ainda não marcou?{' '}
          <Link to="/marcar" className="font-semibold text-tinta underline-offset-2 hover:underline">
            Marcar consulta
          </Link>
        </p>
      </form>
    </LayoutUtente>
  )
}

function Senha({ codigo }: { codigo: string }) {
  const estado = useCarregar(`utente:${codigo}`, () => api.estadoUtente(codigo))
  const d = estado.dados

  useEffect(() => {
    if (d) guardarCodigo(codigo)
  }, [d, codigo])

  // Muda a fila, muda a hora: a página actualiza-se sozinha.
  useCanal('sala', d?.unidade_id ?? null, () => estado.recarregar())
  useEffect(() => {
    const t = setInterval(estado.recarregar, 60000)
    return () => clearInterval(t)
  }, [estado.recarregar])

  return (
    <LayoutUtente
      titulo="A sua senha"
      subtitulo="Esta página actualiza-se sozinha."
      ilustracao={
        <div className="relative h-52 w-64">
          <Flutuar className="absolute bottom-4 left-0 -rotate-6">
            <Bilhete senha={d?.senha ?? 'A000'} hora={d?.hora_prevista ? hora(d.hora_prevista) : '--:--'} />
          </Flutuar>
          <Flutuar className="absolute top-2 right-4 w-14 rotate-[20deg]" atraso={0.7}>
            <TesteRapido className="w-full" />
          </Flutuar>
        </div>
      }
    >
      {estado.erro && !d ? (
        <ErroBloco mensagem={estado.erro.includes('404') || estado.erro.toLowerCase().includes('não') ? 'Não encontrámos esta senha. Confirme a ligação que recebeu.' : estado.erro} aoTentar={estado.recarregar} />
      ) : !d ? (
        <Esqueleto linhas={6} />
      ) : (
        <Conteudo d={d} codigo={codigo} aoMudar={estado.recarregar} />
      )}
    </LayoutUtente>
  )
}

function Conteudo({ d, codigo, aoMudar }: { d: EstadoUtente; codigo: string; aoMudar: () => void }) {
  const [aEnviar, setAEnviar] = useState<'pior' | 'desistir' | null>(null)
  const [confirmarDesistencia, setConfirmarDesistencia] = useState(false)
  const [avisado, setAvisado] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  const pior = async () => {
    setAEnviar('pior')
    setErro(null)
    try {
      await api.sintoMePior(codigo)
      setAvisado(true)
      aoMudar()
    } catch (e) {
      setErro(mensagemErro(e))
    } finally {
      setAEnviar(null)
    }
  }

  const desistir = async () => {
    setAEnviar('desistir')
    setErro(null)
    try {
      await api.desistir(codigo)
      aoMudar()
    } catch (e) {
      setErro(mensagemErro(e))
    } finally {
      setAEnviar(null)
      setConfirmarDesistencia(false)
    }
  }

  if (d.estado === 'chamado' || d.estado === 'em_consulta')
    return (
      <motion.div initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={{ type: 'spring', stiffness: 260, damping: 18 }} className="rounded-[6px] bg-menta p-6" role="alert">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <BellRing className="size-4 animate-pulsar" /> É a sua vez
        </div>
        <div className="mt-2 font-titulo text-7xl leading-none">{d.senha}</div>
        <div className="mt-3 font-titulo text-3xl">{d.consultorio}</div>
        <p className="mt-3 text-sm">Dirija-se ao consultório. {d.exame?.estado === 'pronto' ? 'O médico já tem o resultado do teste.' : ''}</p>
      </motion.div>
    )

  if (d.estado === 'atendido')
    return (
      <Cartao className="p-6 text-center">
        <CircleCheck className="mx-auto size-10 text-verde" strokeWidth={1.5} />
        <h2 className="mt-3 text-2xl">Consulta terminada</h2>
        <p className="mt-1 text-sm text-suave">Obrigado por ter vindo. Tem um minuto para dizer como correu?</p>
        <Link to={`/avaliar/${codigo}`} className="mt-4 inline-flex h-10 items-center rounded-[4px] bg-tinta px-4 text-sm font-semibold text-white transition hover:bg-aco active:scale-[.97]">
          Avaliar o atendimento
        </Link>
      </Cartao>
    )

  if (d.estado === 'desistiu' || d.estado === 'faltou')
    return (
      <Cartao className="p-6 text-center">
        <Ticket className="mx-auto size-10 text-linha" strokeWidth={1.5} />
        <h2 className="mt-3 text-2xl">{d.estado === 'desistiu' ? 'Desistiu da consulta' : 'A vaga passou ao próximo'}</h2>
        <p className="mt-1 text-sm text-suave">A senha {d.senha} já não está na fila. Pode marcar outra consulta quando precisar.</p>
        <Link to="/marcar" className="mt-4 inline-flex h-10 items-center rounded-[4px] bg-tinta px-4 text-sm font-semibold text-white transition hover:bg-aco">
          Marcar consulta
        </Link>
      </Cartao>
    )

  return (
    <div className="space-y-4">
      <Cartao>
        <div className="flex items-end justify-between p-4">
          <div>
            <div className="text-xs text-suave">Senha</div>
            <div className="font-titulo text-5xl leading-none">{d.senha}</div>
          </div>
          <div className="text-right">
            <div className="text-xs text-suave">{d.estado === 'marcado' ? 'Hora marcada' : 'Hora prevista'}</div>
            <div className="relative h-12 overflow-hidden">
              <AnimatePresence mode="popLayout" initial={false}>
                <motion.div
                  key={d.hora_prevista}
                  initial={{ y: 30, opacity: 0 }}
                  animate={{ y: 0, opacity: 1 }}
                  exit={{ y: -30, opacity: 0 }}
                  transition={{ type: 'spring', stiffness: 300, damping: 26 }}
                  className="font-titulo text-5xl leading-none"
                >
                  {hora(d.hora_prevista)}
                </motion.div>
              </AnimatePresence>
            </div>
          </div>
        </div>
        <div className="recorte" />
        <p className="p-4 text-sm">
          {d.posicao ? (
            <>
              Está em <strong>{ordinal(d.posicao)} lugar</strong>. A hora pode mudar se chegar um caso mais urgente.
            </>
          ) : d.estado === 'marcado' ? (
            'Chegue à hora marcada e mostre a senha no balcão.'
          ) : (
            'Já está na unidade. A enfermeira chama-o para a triagem.'
          )}
        </p>
      </Cartao>

      <AnimatePresence>{d.exame && d.exame.estado !== 'recusado' && d.exame.estado !== 'expirado' && <AvisoExame exame={d.exame} />}</AnimatePresence>

      {d.percurso.length > 0 && (
        <Cartao className="p-4">
          <TituloCartao icone={CircleCheck}>O seu percurso</TituloCartao>
          <ol className="mt-2">
            {d.percurso.map((p, i) => (
              <motion.li key={p.etapa} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.07 }} className="flex gap-3 border-t border-linha py-2.5 first:border-0">
                <span
                  className={cx(
                    'mt-1.5 size-2.5 shrink-0 rounded-full',
                    p.estado === 'feito' && 'bg-tinta',
                    p.estado === 'agora' && 'animate-pulsar border-[1.5px] border-verde bg-menta',
                    p.estado === 'por_fazer' && 'border-[1.5px] border-tinta bg-white',
                  )}
                />
                <div className="flex-1 text-sm">
                  <div className="font-semibold">{p.etapa}</div>
                  <div className="text-suave">{p.descricao}</div>
                </div>
                <span className="text-sm">{hora(p.hora)}</span>
              </motion.li>
            ))}
          </ol>
        </Cartao>
      )}

      <AnimatePresence>
        {avisado && (
          <motion.p initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} className="rounded-[4px] border border-erro/40 bg-white p-3 text-sm" role="status">
            A equipa foi avisada e vai reavaliá-lo. Se piorar muito,{' '}
            <Link to="/urgencia" className="font-semibold text-erro underline">
              vá à urgência
            </Link>
            .
          </motion.p>
        )}
      </AnimatePresence>
      {erro && <p className="text-sm text-erro">{erro}</p>}

      <div className="grid gap-3 sm:grid-cols-2">
        <Botao variante="perigo" onClick={pior} carregando={aEnviar === 'pior'} disabled={avisado}>
          Sinto-me pior
        </Botao>
        <Botao variante={confirmarDesistencia ? 'escuro' : 'contorno'} onClick={confirmarDesistencia ? desistir : () => setConfirmarDesistencia(true)} carregando={aEnviar === 'desistir'}>
          {confirmarDesistencia ? 'Sim, desistir' : 'Desistir da consulta'}
        </Botao>
      </div>
      {confirmarDesistencia && (
        <button onClick={() => setConfirmarDesistencia(false)} className="w-full text-center text-sm text-suave underline-offset-2 hover:underline">
          Afinal não quero desistir
        </button>
      )}
    </div>
  )
}

function AvisoExame({ exame }: { exame: Exame }) {
  const texto =
    exame.estado === 'autorizado'
      ? { t: 'Aproveite a espera', d: `O médico autorizou: faça já o ${exame.nome.toLowerCase()}. O resultado fica pronto às ${hora(exame.resultado_previsto)} e segue para o médico.` }
      : exame.estado === 'pronto'
        ? { t: 'Resultado pronto', d: `O resultado do ${exame.nome.toLowerCase()} já está com o médico.` }
        : { t: 'Pode dar tempo para um teste', d: `A enfermeira pediu um ${exame.nome.toLowerCase()}. Espera a autorização do médico.` }
  return (
    <motion.div key={exame.estado} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className={cx('flex items-start gap-3 rounded-[6px] p-4', exame.estado === 'pedido' ? 'border border-linha bg-white' : 'bg-menta/90')}>
      <TesteRapido className="h-9 w-4 shrink-0" />
      <div>
        <h3 className="text-[17px] font-semibold">{texto.t}</h3>
        <p className="text-sm">{texto.d}</p>
      </div>
    </motion.div>
  )
}
