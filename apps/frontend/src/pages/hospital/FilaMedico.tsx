import { AnimatePresence, motion } from 'motion/react'
import { CircleCheck, CircleMinus, Stethoscope, Users } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import { api } from '../../api/client'
import CartaoUtente from '../../components/CartaoUtente'
import CorPrioridade from '../../components/CorPrioridade'
import { Cabecalho } from '../../components/LayoutProfissional'
import { Avatar, Botao, Cartao, ErroBloco, Esqueleto, Estatisticas, TituloCartao, Vazio } from '../../components/ui'
import { cx } from '../../lib/cx'
import { mensagemErro } from '../../hooks/useFila'
import { useAvisos, useSessao, useUnidade } from '../../lib/contextos'
import { comIdade, hora, passaDoLimite, primeiroNome, resumoFila } from '../../lib/formato'
import type { EpisodioFila } from '../../types'

export default function FilaMedico() {
  const { fila, erro, carregando, recarregar, unidadeId } = useUnidade()
  const { profissional } = useSessao()
  const { avisar } = useAvisos()
  const navegar = useNavigate()
  const [aChamar, setAChamar] = useState(false)
  const [aFechar, setAFechar] = useState<number | null>(null)

  const eps = useMemo(() => fila?.episodios ?? [], [fila])
  const espera = resumoFila(fila).espera
  const emConsulta = eps.filter((e) => e.estado === 'em_consulta' || e.estado === 'chamado')
  const atendidos = eps.filter((e) => e.estado === 'atendido').sort((a, b) => (b.atendido_em ?? '').localeCompare(a.atendido_em ?? ''))

  const chamarProximo = async () => {
    setAChamar(true)
    try {
      const e = await api.chamarProximo(unidadeId, 'consulta')
      if (e) {
        avisar(`${e.senha} chamado`, 'info', 'A senha aparece no ecrã da sala e no telemóvel.')
        navegar('/medico')
      } else avisar('Não há ninguém à espera', 'info')
      recarregar()
    } catch (e) {
      avisar('Não foi possível chamar', 'erro', mensagemErro(e))
    } finally {
      setAChamar(false)
    }
  }

  const atendido = async (e: EpisodioFila) => {
    setAFechar(e.id)
    try {
      await api.actualizarEpisodio(e.id, { estado: 'atendido' })
      avisar(`${e.senha} atendido`, 'sucesso')
      recarregar()
    } catch (err) {
      avisar('Não foi possível guardar', 'erro', mensagemErro(err))
    } finally {
      setAFechar(null)
    }
  }

  return (
    <>
      <Cabecalho
        titulo="Fila"
        accao={
          <Botao variante="menta" onClick={chamarProximo} carregando={aChamar}>
            Chamar próximo
          </Botao>
        }
      />
      <Estatisticas
        className="mb-5"
        itens={[
          { icone: Users, valor: fila ? espera.length : null, rotulo: 'à espera' },
          { icone: Stethoscope, valor: fila ? emConsulta.length : null, rotulo: 'em consulta' },
          { icone: CircleCheck, valor: fila ? atendidos.length : null, rotulo: 'atendidos' },
          { icone: CircleMinus, valor: fila ? eps.filter((e) => e.estado === 'faltou').length : null, rotulo: 'faltou' },
        ]}
      />

      {erro && !fila ? (
        <ErroBloco mensagem={erro} aoTentar={recarregar} />
      ) : carregando && !fila ? (
        <Esqueleto linhas={8} />
      ) : (
        <div className="grid gap-5 lg:grid-cols-[1fr_250px] lg:items-start">
          <div className="space-y-5">
            <section>
              <TituloCartao icone={Stethoscope} className="mb-2">
                Em consulta
              </TituloCartao>
              {emConsulta.length === 0 ? (
                <p className="text-sm text-suave">Nenhum consultório ocupado.</p>
              ) : (
                <div className="grid gap-3 sm:grid-cols-2">
                  <AnimatePresence initial={false}>
                    {emConsulta.map((e) => {
                      const meu = e.medico_id === profissional?.id
                      return (
                        <motion.div key={e.id} layout initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.95 }}>
                          <CartaoUtente senha={e.senha} nome={e.nome} idade={e.idade} prioridade={e.prioridade}>
                            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                              <span className="text-xs text-suave">
                                {meu ? '' : `${e.medico_nome ?? 'Médico'}, `}
                                {meu ? 'Desde' : 'desde'} as {hora(e.chamado_em)}
                              </span>
                              {meu && (
                                <Botao onClick={() => atendido(e)} carregando={aFechar === e.id} disabled={e.estado !== 'em_consulta'}>
                                  Marcar como atendido
                                </Botao>
                              )}
                            </div>
                          </CartaoUtente>
                        </motion.div>
                      )
                    })}
                  </AnimatePresence>
                </div>
              )}
            </section>

            <section>
              <TituloCartao icone={Users} className="mb-2">
                Lista de espera
              </TituloCartao>
              {espera.length === 0 ? (
                <Cartao>
                  <Vazio icone={Users}>Ninguém à espera.</Vazio>
                </Cartao>
              ) : (
                <Cartao className="overflow-hidden">
                  <table className="w-full text-sm">
                    <thead className="hidden border-b-2 border-linha text-left text-xs text-suave sm:table-header-group">
                      <tr>
                        {['Senha', 'Utente', 'Prioridade', 'Limite', 'Previsão'].map((c, i) => (
                          <th key={c} className={cx('px-3 py-2.5 font-normal', i === 4 && 'text-right')}>
                            {c}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      <AnimatePresence initial={false}>
                        {espera.map((e) => (
                          <motion.tr key={e.id} layout="position" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="border-b border-linha/70 last:border-0">
                            <td className="px-3 py-2.5 font-titulo text-[15px]">{e.senha}</td>
                            <td className="px-3 py-2.5">
                              <span className="flex items-center gap-2">
                                <Avatar nome={e.nome} /> {comIdade(e.nome, e.idade)}
                              </span>
                            </td>
                            <td className="hidden px-3 py-2.5 sm:table-cell">{e.prioridade && <CorPrioridade prioridade={e.prioridade} />}</td>
                            <td className="hidden px-3 py-2.5 text-suave sm:table-cell">{e.prioridade === 'vermelho' ? 'Já' : hora(e.hora_limite)}</td>
                            <td className={cx('px-3 py-2.5 text-right font-semibold', passaDoLimite(e) && 'text-erro')}>{e.prioridade === 'vermelho' ? 'Agora' : hora(e.hora_prevista)}</td>
                          </motion.tr>
                        ))}
                      </AnimatePresence>
                    </tbody>
                  </table>
                </Cartao>
              )}
            </section>
          </div>

          <Cartao className="p-4">
            <TituloCartao icone={CircleCheck}>Atendidos hoje</TituloCartao>
            {atendidos.length === 0 ? (
              <p className="mt-3 text-sm text-suave">Ainda ninguém.</p>
            ) : (
              <ul className="mt-2">
                <AnimatePresence initial={false}>
                  {atendidos.map((e) => (
                    <motion.li key={e.id} layout initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} className="flex items-center gap-3 border-t border-linha py-2.5">
                      <Avatar nome={e.nome} grande />
                      <div className="flex-1 leading-tight">
                        <div className="font-titulo">{e.senha}</div>
                        <div className="text-xs text-suave">{primeiroNome(e.nome)}</div>
                      </div>
                      <div className="text-right text-xs leading-tight">
                        <div>{hora(e.atendido_em)}</div>
                        <div className="text-suave">{e.medico_nome}</div>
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
