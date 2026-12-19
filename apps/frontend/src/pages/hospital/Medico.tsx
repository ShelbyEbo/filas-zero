import { AnimatePresence, motion } from 'motion/react'
import { Activity, Stethoscope } from 'lucide-react'
import { useState } from 'react'
import { api } from '../../api/client'
import { LinhaSinal } from '../../components/BarraSinal'
import CartaoUtente from '../../components/CartaoUtente'
import CorPrioridade, { PontoPrioridade } from '../../components/CorPrioridade'
import { TesteRapido } from '../../components/ilustracoes/Ilustracoes'
import { Cabecalho } from '../../components/LayoutProfissional'
import { AreaTexto, Avatar, Botao, Cartao, ErroBloco, Esqueleto, Seleccao, TituloCartao, Vazio } from '../../components/ui'
import { cx } from '../../lib/cx'
import { mensagemErro, useCarregar } from '../../hooks/useFila'
import { useAvisos, useEventos, useSessao, useUnidade } from '../../lib/contextos'
import { comIdade, hora, primeiroNome, PRIORIDADES, resumoFila } from '../../lib/formato'
import { SINAIS_PERIGO } from '../../lib/vocabulario'
import type { EpisodioDetalhe, Exame, Prioridade } from '../../types'

export default function Medico() {
  const { fila, erro, carregando, recarregar, unidadeId } = useUnidade()
  const { profissional } = useSessao()
  const { avisar } = useAvisos()
  const [aChamar, setAChamar] = useState(false)

  const actual = fila?.episodios.find((e) => (e.estado === 'em_consulta' || e.estado === 'chamado') && e.medico_id === profissional?.id) ?? null
  const detalhe = useCarregar(actual ? `ep:${actual.id}:${actual.estado}` : null, () => api.episodio(actual!.id))
  const aSeguir = resumoFila(fila).espera.slice(0, 4)

  useEventos((e) => {
    if (e.tipo === 'ResultadoPronto' && e.dados.episodio_id === actual?.id) detalhe.recarregar()
  })

  const chamarProximo = async () => {
    setAChamar(true)
    try {
      const e = await api.chamarProximo(unidadeId, 'consulta')
      if (!e) avisar('Não há ninguém à espera', 'info')
      recarregar()
    } catch (e) {
      avisar('Não foi possível chamar', 'erro', mensagemErro(e))
    } finally {
      setAChamar(false)
    }
  }

  return (
    <>
      <Cabecalho titulo="Em consulta" />
      {erro && !fila ? (
        <ErroBloco mensagem={erro} aoTentar={recarregar} />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[1fr_250px] lg:items-start">
          <AnimatePresence mode="wait">
            {carregando && !fila ? (
              <Cartao key="a-carregar" className="p-5">
                <Esqueleto linhas={6} />
              </Cartao>
            ) : !actual ? (
              <Cartao key="vazio" exit={{ opacity: 0 }} className="p-5">
                <Vazio icone={Stethoscope}>
                  Não tem nenhum utente em consulta.
                  <Botao variante="menta" className="mt-2" onClick={chamarProximo} carregando={aChamar} disabled={aSeguir.length === 0}>
                    Chamar próximo
                  </Botao>
                </Vazio>
              </Cartao>
            ) : detalhe.erro ? (
              <ErroBloco key="erro" mensagem={detalhe.erro} aoTentar={detalhe.recarregar} />
            ) : !detalhe.dados ? (
              <Cartao key="detalhe-a-carregar" className="p-5">
                <Esqueleto linhas={6} />
              </Cartao>
            ) : (
              <motion.div key={actual.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, x: 60, transition: { duration: 0.25 } }}>
                <FichaConsulta ep={detalhe.dados} aoMudar={() => (recarregar(), detalhe.recarregar())} />
              </motion.div>
            )}
          </AnimatePresence>

          <Cartao className="p-4">
            <TituloCartao>A seguir</TituloCartao>
            {aSeguir.length === 0 ? (
              <p className="mt-3 text-sm text-suave">Ninguém à espera.</p>
            ) : (
              <ul className="mt-2">
                <AnimatePresence initial={false}>
                  {aSeguir.map((e) => (
                    <motion.li key={e.id} layout initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="flex items-center gap-3 border-t border-linha py-2.5">
                      <Avatar nome={e.nome} grande />
                      <div className="min-w-0 flex-1 leading-tight">
                        <div className="font-titulo">{e.senha}</div>
                        <div className="text-xs text-suave">{comIdade(e.nome, e.idade)}</div>
                      </div>
                      <div className="text-right text-xs leading-tight">
                        {e.prioridade && <CorPrioridade prioridade={e.prioridade} className="text-xs" />}
                        <div className="mt-0.5 text-suave">{e.prioridade === 'vermelho' ? 'Agora' : hora(e.hora_prevista)}</div>
                      </div>
                    </motion.li>
                  ))}
                </AnimatePresence>
              </ul>
            )}
          </Cartao>
        </div>
      )}
    </>
  )
}

function FichaConsulta({ ep, aoMudar }: { ep: EpisodioDetalhe; aoMudar: () => void }) {
  const { avisar } = useAvisos()
  const config = useCarregar('config-consulta', api.configConsulta)
  const [notas, setNotas] = useState('')
  const [motivo, setMotivo] = useState('')
  const [destino, setDestino] = useState('')
  const [aGuardar, setAGuardar] = useState<string | null>(null)
  const [mudarPrioridade, setMudarPrioridade] = useState(false)

  const exame = [...ep.exames].reverse().find((x) => x.estado !== 'recusado') ?? null
  const t = ep.triagem
  const sinais = t?.sinais_perigo.length ? t.sinais_perigo.map((s) => SINAIS_PERIGO.find((x) => x.id === s)?.nome ?? s).join(', ') : 'Nenhum observado'

  const accao = async (nome: string, fn: () => Promise<unknown>, sucesso: string, detalhe?: string) => {
    setAGuardar(nome)
    try {
      await fn()
      avisar(sucesso, 'sucesso', detalhe)
      aoMudar()
    } catch (e) {
      avisar('Não foi possível guardar', 'erro', mensagemErro(e))
    } finally {
      setAGuardar(null)
    }
  }

  const atendido = () =>
    accao(
      'atendido',
      () => api.actualizarEpisodio(ep.id, { estado: 'atendido', notas, motivo_confirmado: motivo || undefined, destino: destino || undefined }),
      `${ep.senha} atendido`,
      'A senha saiu da lista de espera em todos os ecrãs.',
    )

  const novaPrioridade = (p: Prioridade) => {
    setMudarPrioridade(false)
    accao('prioridade', () => api.actualizarEpisodio(ep.id, { prioridade: p }), 'Prioridade alterada', 'A fila foi recalculada.')
  }

  return (
    <CartaoUtente senha={ep.senha} nome={ep.nome} idade={ep.idade} prioridade={ep.prioridade} grande>
      {ep.estado === 'chamado' && (
        <div className="mb-4 flex flex-col gap-3 rounded-[4px] border border-menta bg-seleccao p-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-sm">
            Chamado às {hora(ep.chamado_em)}. {primeiroNome(ep.nome)} está a caminho do consultório.
          </p>
          <Botao variante="menta" onClick={() => accao('iniciar', () => api.actualizarEpisodio(ep.id, { estado: 'em_consulta' }), 'Consulta iniciada')} carregando={aGuardar === 'iniciar'}>
            Iniciar consulta
          </Botao>
        </div>
      )}

      <AnimatePresence>{exame && <CartaoExame exame={exame} aoMudar={aoMudar} />}</AnimatePresence>

      <div className="mt-4 grid gap-6 md:grid-cols-2">
        <div className="space-y-3 text-sm">
          <div>
            <h3 className="font-semibold">Queixas</h3>
            <p>{ep.queixas || '—'}</p>
          </div>
          <div>
            <h3 className="font-semibold">Sinais de perigo</h3>
            <p>{sinais}</p>
          </div>
          {t && (
            <p className="text-xs text-suave">
              Triagem às {hora(t.criada_em)}
              {t.enfermeiro_nome ? ` pela ${t.enfermeiro_nome}` : ''}
            </p>
          )}
        </div>
        <div>
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
            <Activity className="size-4" /> Sinais vitais
          </h3>
          <div className="space-y-4">
            <LinhaSinal sinal="temperatura" valor={t?.temperatura ?? null} />
            <LinhaSinal sinal="oxigenio" valor={t?.oxigenio ?? null} />
            <LinhaSinal sinal="pulso" valor={t?.pulso ?? null} />
          </div>
        </div>
      </div>

      <AreaTexto rotulo="Notas da consulta" className="mt-5" placeholder="Escreva aqui" value={notas} onChange={(e) => setNotas(e.target.value)} />
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <Seleccao rotulo="Motivo confirmado" value={motivo} onChange={(e) => setMotivo(e.target.value)}>
          <option value="">Escolher</option>
          {config.dados?.motivos.map((m) => (
            <option key={m.codigo} value={m.codigo}>
              {m.nome}
            </option>
          ))}
        </Seleccao>
        {!!config.dados?.destinos.length && (
          <Seleccao rotulo="Destino" value={destino} onChange={(e) => setDestino(e.target.value)}>
            <option value="">Escolher</option>
            {config.dados.destinos.map((d) => (
              <option key={d.codigo} value={d.codigo}>
                {d.nome}
              </option>
            ))}
          </Seleccao>
        )}
      </div>

      <AnimatePresence>
        {mudarPrioridade && (
          <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} className="overflow-hidden">
            <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-5">
              {PRIORIDADES.map((p) => (
                <button
                  key={p.id}
                  onClick={() => novaPrioridade(p.id)}
                  disabled={p.id === ep.prioridade}
                  className={cx('flex items-center gap-2 rounded-[4px] border px-3 py-2 text-sm transition hover:border-tinta', p.id === ep.prioridade ? 'border-tinta bg-seleccao' : 'border-linha')}
                >
                  <PontoPrioridade prioridade={p.id} /> {p.nome}
                </button>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="mt-4 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Botao variante="contorno" onClick={() => setMudarPrioridade((m) => !m)} carregando={aGuardar === 'prioridade'}>
          Alterar prioridade
        </Botao>
        <Botao onClick={atendido} carregando={aGuardar === 'atendido'} disabled={ep.estado !== 'em_consulta' || !motivo}>
          Marcar como atendido
        </Botao>
      </div>
      <p className="mt-3 text-right text-xs text-suave">
        {ep.estado === 'em_consulta' && !motivo ? 'Escolha o motivo confirmado para terminar. ' : ''}Ao marcar como atendido, a senha {ep.senha} sai da lista de espera em todos os ecrãs.
      </p>
    </CartaoUtente>
  )
}

function CartaoExame({ exame, aoMudar }: { exame: Exame; aoMudar: () => void }) {
  const { avisar } = useAvisos()
  const [aDecidir, setADecidir] = useState(false)
  const decidir = async (d: 'autorizado' | 'recusado') => {
    setADecidir(true)
    try {
      await api.decidirExame(exame.id, d)
      avisar(d === 'autorizado' ? `${exame.nome} autorizado` : `${exame.nome} recusado`, 'sucesso')
      aoMudar()
    } catch (e) {
      avisar('Não foi possível decidir', 'erro', mensagemErro(e))
    } finally {
      setADecidir(false)
    }
  }

  const pronto = exame.estado === 'pronto'
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.97 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0 }}
      className={cx('flex items-start gap-3 rounded-[4px] p-4', pronto ? 'bg-menta/90' : 'border border-linha bg-fundo/60')}
    >
      <TesteRapido className="h-9 w-4 shrink-0" />
      <div className="flex-1">
        {pronto ? (
          <>
            <h3 className="text-[17px] font-semibold">
              {exame.nome}: {exame.resultado}
            </h3>
            <p className="text-sm">
              Pedido {exame.pedido_por_nome ? `pela ${exame.pedido_por_nome}` : ''}, autorizado às {hora(exame.decidido_em)}, resultado às {hora(exame.resultado_em)}
            </p>
          </>
        ) : exame.estado === 'autorizado' ? (
          <>
            <h3 className="text-[17px] font-semibold">{exame.nome} em curso</h3>
            <p className="text-sm">Resultado previsto às {hora(exame.resultado_previsto)}. Aparece aqui logo que estiver pronto.</p>
          </>
        ) : exame.estado === 'pedido' ? (
          <>
            <h3 className="text-[17px] font-semibold">{exame.nome}: espera a sua autorização</h3>
            <p className="text-sm">Pedido {exame.pedido_por_nome ? `pela ${exame.pedido_por_nome}` : ''}. Autorizar até às {hora(exame.autorizar_ate)}.</p>
            <div className="mt-3 flex gap-2">
              <Botao onClick={() => decidir('autorizado')} carregando={aDecidir}>
                Autorizar
              </Botao>
              <Botao variante="contorno" onClick={() => decidir('recusado')} disabled={aDecidir}>
                Recusar
              </Botao>
            </div>
          </>
        ) : (
          <h3 className="text-[17px] font-semibold">{exame.nome}: sem resposta a tempo, a consulta manteve a hora</h3>
        )}
      </div>
    </motion.div>
  )
}
