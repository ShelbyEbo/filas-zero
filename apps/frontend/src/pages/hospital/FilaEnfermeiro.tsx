import { AnimatePresence, motion } from 'motion/react'
import { Activity, CircleCheck, Clock, ListOrdered, Users } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router'
import { api } from '../../api/client'
import CorPrioridade from '../../components/CorPrioridade'
import { Cabecalho } from '../../components/LayoutProfissional'
import { Avatar, Cartao, ErroBloco, Esqueleto, Estatisticas, Vazio } from '../../components/ui'
import { cx } from '../../lib/cx'
import { mensagemErro } from '../../hooks/useFila'
import { useAvisos, useUnidade } from '../../lib/contextos'
import { comIdade, duracao, enquantoEspera, hora, passaDoLimite, resumoFila } from '../../lib/formato'
import type { EpisodioFila } from '../../types'


export default function FilaEnfermeiro() {
  const { fila, erro, carregando, recarregar } = useUnidade()
  const r = useMemo(() => resumoFila(fila), [fila])
  // A última triagem fica realçada, como no ecrã do enfermeiro.
  const ultimo = r.espera.reduce<EpisodioFila | null>((a, e) => (!a || (e.triado_em ?? '') > (a.triado_em ?? '') ? e : a), null)

  return (
    <>
      <Cabecalho titulo="Fila" />
      <Estatisticas
        className="mb-5"
        itens={[
          { icone: Users, valor: fila ? r.espera.length : null, rotulo: 'à espera' },
          { icone: Clock, valor: fila ? r.media : null, depois: ' min', rotulo: 'espera média até agora' },
          { icone: CircleCheck, valor: fila ? r.dentro : null, depois: ` de ${r.espera.length}`, rotulo: 'previstos dentro do limite' },
          { icone: Activity, valor: fila ? r.porTriar : null, rotulo: 'por triar' },
        ]}
      />
      {erro && !fila ? (
        <ErroBloco mensagem={erro} aoTentar={recarregar} />
      ) : carregando && !fila ? (
        <Cartao className="p-4">
          <Esqueleto linhas={9} />
        </Cartao>
      ) : r.espera.length === 0 ? (
        <Cartao>
          <Vazio icone={ListOrdered}>A fila está vazia.</Vazio>
        </Cartao>
      ) : (
        <TabelaFila episodios={r.espera} realce={ultimo?.id} />
      )}
    </>
  )
}

function TabelaFila({ episodios, realce }: { episodios: EpisodioFila[]; realce?: number }) {
  return (
    <>
      <Cartao className="hidden overflow-hidden lg:block">
        <table className="w-full text-sm">
          <thead className="border-b-2 border-linha text-left text-xs text-suave">
            <tr>
              {['Senha', 'Utente', 'Prioridade', 'Origem', 'Espera', 'Limite', 'Enquanto espera', 'Previsão'].map((c, i) => (
                <th key={c} className={cx('px-3 py-2.5 font-normal', i === 7 && 'text-right')}>
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <AnimatePresence initial={false}>
              {episodios.map((e) => {
                const atrasado = passaDoLimite(e)
                return (
                  <motion.tr
                    key={e.id}
                    layout="position"
                    initial={{ opacity: 0, backgroundColor: '#A8E6CF' }}
                    animate={{ opacity: 1, backgroundColor: realce === e.id ? '#E6F7F0' : 'rgba(255,255,255,0)' }}
                    exit={{ opacity: 0 }}
                    transition={{ layout: { type: 'spring', stiffness: 300, damping: 30 }, backgroundColor: { duration: 1.2 } }}
                    className="border-b border-linha/70 last:border-0"
                  >
                    <td className="px-3 py-2.5 font-titulo text-[15px]">{e.senha}</td>
                    <td className="px-3 py-2.5">
                      <span className="flex items-center gap-2">
                        <Avatar nome={e.nome} /> {comIdade(e.nome, e.idade)}
                      </span>
                    </td>
                    <td className="px-3 py-2.5">{e.prioridade && <CorPrioridade prioridade={e.prioridade} forte={e.prioridade === 'vermelho' || e.prioridade === 'laranja'} />}</td>
                    <td className="px-3 py-2.5 text-suave">{e.com_marcacao ? 'Com marcação' : 'Sem marcação'}</td>
                    <td className="px-3 py-2.5">{duracao(e.espera_min)}</td>
                    <td className="px-3 py-2.5">{e.prioridade === 'vermelho' ? 'Já' : hora(e.hora_limite)}</td>
                    <td className="px-3 py-2.5">
                      <EnquantoEspera e={e} />
                    </td>
                    <td className={cx('px-3 py-2.5 text-right font-semibold', atrasado && 'text-erro')}>{e.prioridade === 'vermelho' ? 'Agora' : hora(e.hora_prevista)}</td>
                  </motion.tr>
                )
              })}
            </AnimatePresence>
          </tbody>
        </table>
      </Cartao>

      <ul className="overflow-hidden rounded-[6px] border border-linha bg-white lg:hidden">
        {episodios.map((e) => (
          <motion.li key={e.id} layout="position" className={cx('border-b border-linha p-3 last:border-0', realce === e.id && 'bg-seleccao')}>
            <div className="flex justify-between">
              <span className="font-titulo">{e.senha}</span>
              <span className={cx('text-sm font-semibold', passaDoLimite(e) && 'text-erro')}>{e.prioridade === 'vermelho' ? 'Agora' : hora(e.hora_prevista)}</span>
            </div>
            <div className="mt-1 flex justify-between text-sm">
              <span className="flex items-center gap-2">
                <Avatar nome={e.nome} /> {comIdade(e.nome, e.idade)}
              </span>
              {e.prioridade && <CorPrioridade prioridade={e.prioridade} className="text-xs" />}
            </div>
            <div className="mt-1 text-xs text-suave">
              Espera {duracao(e.espera_min)}
              {e.prioridade !== 'vermelho' && `, limite ${hora(e.hora_limite)}`}
            </div>
            <div className="mt-1 text-xs">
              <EnquantoEspera e={e} />
            </div>
          </motion.li>
        ))}
      </ul>
    </>
  )
}

/** "Reavaliar e avisar", "Resultado pronto", "Espera autorização até às…", e o registo do resultado. */
function EnquantoEspera({ e }: { e: EpisodioFila }) {
  const { avisar } = useAvisos()
  const { recarregar } = useUnidade()
  const [aGuardar, setAGuardar] = useState(false)
  const info = enquantoEspera(e)
  if (!info) return null

  if (info.tom === 'erro')
    return (
      <Link to={`/enfermeiro?episodio=${e.id}`} className="font-semibold text-erro underline-offset-2 hover:underline">
        {info.texto}
      </Link>
    )

  const guardar = async (resultado: string) => {
    if (!e.exame) return
    setAGuardar(true)
    try {
      await api.guardarResultado(e.exame.id, resultado)
      avisar(`Resultado de ${e.senha} guardado`, 'sucesso', 'O médico já o vê na consulta.')
      recarregar()
    } catch (err) {
      avisar('Não foi possível guardar o resultado', 'erro', mensagemErro(err))
    } finally {
      setAGuardar(false)
    }
  }

  return (
    <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
      <span className={cx(info.tom === 'forte' && 'font-semibold')}>{info.texto}</span>
      {e.exame?.estado === 'autorizado' && (
        <span className="flex gap-1">
          {['Positivo', 'Negativo'].map((r) => (
            <button
              key={r}
              disabled={aGuardar}
              onClick={() => guardar(r.toLowerCase())}
              className="rounded border border-linha px-1.5 py-0.5 text-[11px] transition hover:border-tinta hover:bg-seleccao disabled:opacity-50"
            >
              {r}
            </button>
          ))}
        </span>
      )}
    </span>
  )
}
