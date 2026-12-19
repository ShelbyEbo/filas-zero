import { AnimatePresence, motion } from 'motion/react'
import { CalendarClock, ChartLine, CircleCheck, Clock, MapPinned, Stethoscope, TestTubeDiagonal, Users } from 'lucide-react'
import { useState } from 'react'
import { api } from '../../api/client'
import { Chegadas, PrevisaoLimite, TempoPorEtapa } from '../../components/Graficos'
import { Cabecalho } from '../../components/LayoutProfissional'
import { Avatar, Botao, Cartao, ErroBloco, Esqueleto, Estatisticas, TituloCartao } from '../../components/ui'
import { cx } from '../../lib/cx'
import { mensagemErro, useCarregar } from '../../hooks/useFila'
import { useAvisos, useEventos, useUnidade } from '../../lib/contextos'
import { hora, passaDoLimite, resumoFila } from '../../lib/formato'
import { ESTADOS_PROFISSIONAL } from '../../lib/vocabulario'
import type { Profissional } from '../../types'

export default function Direccao() {
  const { fila, erro, recarregar, unidadeId } = useUnidade()
  const { avisar } = useAvisos()
  const painel = useCarregar(`painel:${unidadeId}`, () => api.painel(unidadeId))
  const medicos = useCarregar(`profissionais:${unidadeId}`, () => api.profissionais(unidadeId))
  const [aAvisar, setAAvisar] = useState<number | null>(null)
  const [avisados, setAvisados] = useState<number[]>([])

  useEventos((e) => {
    if (e.tipo === 'FilaActualizada') painel.recarregar()
  })

  const r = resumoFila(fila)
  const atrasados = r.espera.filter((e) => passaDoLimite(e) && !avisados.includes(e.id))
  const alerta = atrasados[0]

  const reavaliar = async (id: number) => {
    setAAvisar(id)
    try {
      await api.reavaliar(id)
      setAvisados((a) => [...a, id])
      avisar('Enfermeira avisada', 'sucesso', 'A utente recebe a nova hora depois da reavaliação.')
    } catch (e) {
      avisar('Não foi possível avisar', 'erro', mensagemErro(e))
    } finally {
      setAAvisar(null)
    }
  }

  return (
    <>
      <Cabecalho titulo="Visão geral" />

      <AnimatePresence>
        {alerta && (
          <motion.div
            key={alerta.id}
            initial={{ opacity: 0, y: -10, height: 0 }}
            animate={{ opacity: 1, y: 0, height: 'auto' }}
            exit={{ opacity: 0, height: 0, marginBottom: 0 }}
            className="mb-5 overflow-hidden"
          >
            <div className="flex flex-col gap-3 rounded-[6px] border-2 border-tinta bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-lg">
                  A senha {alerta.senha} vai passar do limite
                  {atrasados.length > 1 && <span className="text-sm text-suave"> (e mais {atrasados.length - 1})</span>}
                </h2>
                <p className="text-sm">
                  Previsão {hora(alerta.hora_prevista)}, limite {hora(alerta.hora_limite)}. A enfermeira reavalia e o utente recebe a nova hora.
                </p>
              </div>
              <Botao onClick={() => reavaliar(alerta.id)} carregando={aAvisar === alerta.id}>
                Reavaliar e avisar
              </Botao>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <Estatisticas
        className="mb-5"
        itens={[
          { icone: Users, valor: fila ? r.espera.length : null, rotulo: 'à espera' },
          { icone: Clock, valor: fila ? r.media : null, depois: ' min', rotulo: 'espera média até agora' },
          { icone: CircleCheck, valor: fila ? r.dentro : null, depois: ` de ${r.espera.length}`, rotulo: 'previstos dentro do limite' },
          { icone: TestTubeDiagonal, valor: painel.dados?.exames_por_autorizar ?? null, rotulo: 'exames por autorizar' },
        ]}
      />

      {erro && !fila && <ErroBloco mensagem={erro} aoTentar={recarregar} />}

      <div className="grid gap-4 lg:grid-cols-[1fr_280px]">
        <Cartao className="p-4">
          <div className="mb-3 flex items-center justify-between">
            <TituloCartao>Previsão e limite de cada senha</TituloCartao>
            <span className="flex items-center gap-3 text-xs text-suave">
              <span className="flex items-center gap-1">
                <span className="size-2 rounded-full bg-tinta" /> Previsão
              </span>
              <span className="flex items-center gap-1">
                <span className="h-3 w-0.5 bg-tinta" /> Limite
              </span>
            </span>
          </div>
          {!fila ? <Esqueleto linhas={6} /> : r.espera.length === 0 ? <p className="py-6 text-center text-sm text-suave">Ninguém à espera.</p> : <PrevisaoLimite episodios={r.espera} agora={fila.agora} />}
        </Cartao>

        <Cartao className="p-4">
          <TituloCartao icone={Stethoscope}>Médicos</TituloCartao>
          {medicos.erro ? (
            <p className="mt-3 text-sm text-erro">{medicos.erro}</p>
          ) : !medicos.dados ? (
            <Esqueleto className="mt-3" linhas={4} />
          ) : (
            <ListaMedicos medicos={medicos.dados.filter((m) => m.papel === 'medico')} />
          )}
        </Cartao>
      </div>

      <GraficosOntem painel={painel} className="mt-4" />
      <PorMunicipio className="mt-4" />
    </>
  )
}

/** Maquete do painel do Ministério: totais por município, motivos com menos de 5 casos escondidos. */
export function PorMunicipio({ className }: { className?: string }) {
  const m = useCarregar('municipios', () => api.municipios())
  return (
    <Cartao className={cx('p-4', className)}>
      <TituloCartao icone={MapPinned}>Hoje, por município (maquete do Ministério)</TituloCartao>
      {m.erro ? (
        <ErroBloco mensagem={m.erro} aoTentar={m.recarregar} />
      ) : !m.dados ? (
        <Esqueleto className="mt-3" linhas={3} />
      ) : (
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-suave">
              <tr>
                <th className="py-2 pr-3 font-medium">Município</th>
                <th className="py-2 pr-3 font-medium">Unidades</th>
                <th className="py-2 pr-3 text-right font-medium">Chegadas</th>
                <th className="py-2 pr-3 text-right font-medium">Atendidos</th>
                <th className="py-2 pr-3 text-right font-medium">Espera até ao médico</th>
                <th className="py-2 pr-3 text-right font-medium">Dentro do tempo</th>
                <th className="py-2 font-medium">Motivos</th>
              </tr>
            </thead>
            <tbody>
              {m.dados.map((x) => (
                <tr key={x.municipio} className="border-t border-linha align-top">
                  <td className="py-2 pr-3 font-semibold">{x.municipio}</td>
                  <td className="py-2 pr-3 text-suave">{x.unidades.length}</td>
                  <td className="py-2 pr-3 text-right">{x.chegadas}</td>
                  <td className="py-2 pr-3 text-right">{x.concluidos}</td>
                  <td className="py-2 pr-3 text-right">{x.espera_media_medico_min == null ? '—' : `${Math.round(x.espera_media_medico_min)} min`}</td>
                  <td className="py-2 pr-3 text-right">{x.dentro_do_tempo_alvo_pct == null ? '—' : `${x.dentro_do_tempo_alvo_pct}%`}</td>
                  <td className="py-2 text-suave">
                    {x.por_motivo.length ? x.por_motivo.map((p) => `${p.motivo.replace(/_/g, ' ')} ${p.oculto ? '(<5)' : p.total}`).join(' · ') : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Cartao>
  )
}

export function ListaMedicos({ medicos }: { medicos: Profissional[] }) {
  return (
    <ul className="mt-2">
      {medicos.map((m, i) => (
        <motion.li key={m.id} initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.05 }} className="flex items-center gap-3 border-t border-linha py-2.5">
          <Avatar nome={m.nome} grande />
          <div className="min-w-0 flex-1 leading-tight">
            <div className="truncate text-sm">{m.nome}</div>
            <div className="text-xs text-suave">{m.estado === 'em_pausa' && m.pausa_ate ? `Pausa até ${m.pausa_ate}` : m.consultorio}</div>
          </div>
          <EstadoMedico estado={m.estado} />
        </motion.li>
      ))}
    </ul>
  )
}

export function EstadoMedico({ estado }: { estado: Profissional['estado'] }) {
  const ponto = {
    activo: 'bg-tinta',
    noutro_servico: 'border-[1.5px] border-suave bg-white',
    em_pausa: 'bg-linha',
    convite_enviado: 'border-[1.5px] border-verde bg-menta',
  }[estado]
  return (
    <span className="flex shrink-0 items-center gap-1.5 text-xs">
      <span className={cx('size-2 rounded-full', ponto)} />
      {ESTADOS_PROFISSIONAL[estado]}
    </span>
  )
}

export function GraficosOntem({ painel, className }: { painel: ReturnType<typeof useCarregar<Awaited<ReturnType<typeof api.painel>>>>; className?: string }) {
  if (painel.erro) return <ErroBloco mensagem={painel.erro} aoTentar={painel.recarregar} />
  return (
    <div className={cx('grid gap-4 lg:grid-cols-3', className)}>
      <Cartao className="p-4">
        <TituloCartao icone={CalendarClock}>Procura prevista para hoje</TituloCartao>
        <div className="mt-3">
          {painel.dados ? <Chegadas dados={painel.dados.previsao_hoje} vazio="Ainda sem histórico para prever." /> : <Esqueleto linhas={4} />}
        </div>
        {!!painel.dados?.previsao_semanas && (
          <p className="mt-2 text-xs text-suave">Média do mesmo dia nas últimas {painel.dados.previsao_semanas} semanas.</p>
        )}
      </Cartao>
      <Cartao className="p-4">
        <TituloCartao icone={ChartLine}>Chegadas de ontem</TituloCartao>
        <div className="mt-3">{painel.dados ? <Chegadas dados={painel.dados.chegadas_ontem} /> : <Esqueleto linhas={4} />}</div>
      </Cartao>
      <Cartao className="p-4">
        <TituloCartao icone={Clock}>Tempo por etapa, ontem</TituloCartao>
        <div className="mt-4">{painel.dados ? <TempoPorEtapa dados={painel.dados.tempo_por_etapa} /> : <Esqueleto linhas={5} />}</div>
      </Cartao>
    </div>
  )
}
