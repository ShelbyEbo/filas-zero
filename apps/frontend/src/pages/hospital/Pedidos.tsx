import { AnimatePresence, motion } from 'motion/react'
import { CircleCheck, TestTubeDiagonal } from 'lucide-react'
import { useState } from 'react'
import { api } from '../../api/client'
import CartaoUtente from '../../components/CartaoUtente'
import { Cabecalho } from '../../components/LayoutProfissional'
import { Avatar, Botao, Cartao, ErroBloco, Esqueleto, TituloCartao, Vazio } from '../../components/ui'
import { cx } from '../../lib/cx'
import { mensagemErro, useCarregar, useRelogio } from '../../hooks/useFila'
import { useAvisos, useEventos, useUnidade } from '../../lib/contextos'
import { hora, primeiroNome } from '../../lib/formato'
import type { PedidoExame } from '../../types'

const DECISAO: Record<string, string> = { autorizado: 'Autorizado', recusado: 'Recusado', pronto: 'Resultado pronto', expirado: 'Sem resposta' }

export default function Pedidos() {
  const { unidadeId, fila } = useUnidade()
  const { avisar } = useAvisos()
  const pedidos = useCarregar(`pedidos:${unidadeId}`, () => api.pedidosExame(unidadeId))
  const agora = useRelogio(fila?.agora)
  const [aDecidir, setADecidir] = useState<number | null>(null)
  const [decididosAgora, setDecididosAgora] = useState<Record<number, PedidoExame>>({})

  useEventos(() => pedidos.recarregar())

  const todos = (pedidos.dados ?? []).map((p) => decididosAgora[p.id] ?? p)
  const pendentes = todos.filter((p) => p.estado === 'pedido').sort((a, b) => (a.autorizar_ate ?? '').localeCompare(b.autorizar_ate ?? ''))
  const decididos = todos.filter((p) => p.estado !== 'pedido').sort((a, b) => (b.decidido_em ?? '').localeCompare(a.decidido_em ?? ''))

  const decidir = async (p: PedidoExame, d: 'autorizado' | 'recusado') => {
    setADecidir(p.id)
    try {
      const x = await api.decidirExame(p.id, d)
      setDecididosAgora((m) => ({ ...m, [p.id]: { ...p, ...x } }))
      avisar(`${p.nome} ${d === 'autorizado' ? 'autorizado' : 'recusado'}`, 'sucesso', d === 'autorizado' ? `${p.senha} pode fazer o exame agora.` : `${p.senha} mantém a hora da consulta.`)
      pedidos.recarregar()
    } catch (e) {
      avisar('Não foi possível decidir', 'erro', mensagemErro(e))
    } finally {
      setADecidir(null)
    }
  }

  return (
    <>
      <Cabecalho titulo="Pedidos de exame" />
      <p className="-mt-2 mb-4 text-sm">Nenhum exame se faz sem a sua autorização. Os pedidos com menos tempo aparecem primeiro.</p>

      {pedidos.erro && !pedidos.dados ? (
        <ErroBloco mensagem={pedidos.erro} aoTentar={pedidos.recarregar} />
      ) : pedidos.carregando && !pedidos.dados ? (
        <div className="grid gap-4 md:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <Cartao key={i} className="p-4">
              <Esqueleto linhas={5} />
            </Cartao>
          ))}
        </div>
      ) : (
        <>
          {pendentes.length === 0 ? (
            <Cartao className="mb-4">
              <Vazio icone={TestTubeDiagonal}>Não há pedidos à espera de decisão.</Vazio>
            </Cartao>
          ) : (
            <div className="mb-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              <AnimatePresence mode="popLayout">
                {pendentes.map((p, i) => {
                  const expirou = !!agora && !!p.autorizar_ate && new Date(p.autorizar_ate) < agora
                  const minutos = agora && p.autorizar_ate ? Math.round((new Date(p.autorizar_ate).getTime() - agora.getTime()) / 60000) : null
                  return (
                    <motion.div
                      key={p.id}
                      layout
                      initial={{ opacity: 0, y: 16 }}
                      animate={{ opacity: 1, y: 0, transition: { delay: i * 0.06 } }}
                      exit={{ opacity: 0, scale: 0.9, transition: { duration: 0.2 } }}
                    >
                      <CartaoUtente
                        senha={p.senha}
                        nome={p.nome_utente}
                        idade={p.idade}
                        prioridade={p.prioridade}
                        destaque={
                          <div className="px-4 pb-4">
                            <h3 className="text-lg">{p.nome}</h3>
                            <p className="text-sm text-suave">{p.queixas}</p>
                          </div>
                        }
                      >
                        <dl className="divide-y divide-linha text-sm">
                          <div className="flex items-baseline justify-between pb-2">
                            <dt className="text-suave">Autorizar até às</dt>
                            <dd className={cx('font-titulo text-xl', expirou ? 'text-suave line-through' : minutos !== null && minutos <= 5 && 'text-erro')}>{hora(p.autorizar_ate)}</dd>
                          </div>
                          <div className="flex justify-between py-2">
                            <dt className="text-suave">Consulta prevista</dt>
                            <dd>{hora(p.hora_prevista)}</dd>
                          </div>
                          <div className="flex justify-between pt-2">
                            <dt className="text-suave">Pedido por</dt>
                            <dd>{p.pedido_por_nome}</dd>
                          </div>
                        </dl>
                        {expirou ? (
                          <p className="mt-4 text-sm text-suave">Passou a hora: a consulta mantém-se às {hora(p.hora_prevista)}.</p>
                        ) : (
                          <div className="mt-4 grid grid-cols-2 gap-2">
                            <Botao onClick={() => decidir(p, 'autorizado')} carregando={aDecidir === p.id}>
                              Autorizar
                            </Botao>
                            <Botao variante="contorno" onClick={() => decidir(p, 'recusado')} disabled={aDecidir === p.id}>
                              Recusar
                            </Botao>
                          </div>
                        )}
                      </CartaoUtente>
                    </motion.div>
                  )
                })}
              </AnimatePresence>
            </div>
          )}

          <Cartao className="p-4">
            <TituloCartao icone={CircleCheck}>Já decididos</TituloCartao>
            {decididos.length === 0 ? (
              <p className="mt-3 text-sm text-suave">Ainda nenhum hoje.</p>
            ) : (
              <ul className="mt-2">
                <AnimatePresence initial={false}>
                  {decididos.map((p) => (
                    <motion.li key={p.id} layout initial={{ opacity: 0, backgroundColor: '#E6F7F0' }} animate={{ opacity: 1, backgroundColor: 'rgba(255,255,255,0)' }} transition={{ duration: 1.2 }} className="flex items-center gap-3 border-t border-linha py-2.5">
                      <Avatar nome={p.nome_utente} grande />
                      <div className="flex-1 leading-tight">
                        <div className="font-titulo">{p.senha}</div>
                        <div className="text-sm">
                          {primeiroNome(p.nome_utente)}, {p.nome.charAt(0).toLowerCase() + p.nome.slice(1)}
                        </div>
                      </div>
                      <div className="text-right text-sm leading-tight">
                        <div>{DECISAO[p.estado]}</div>
                        <div className="text-xs text-suave">{hora(p.decidido_em)}</div>
                      </div>
                    </motion.li>
                  ))}
                </AnimatePresence>
              </ul>
            )}
          </Cartao>
        </>
      )}
    </>
  )
}
