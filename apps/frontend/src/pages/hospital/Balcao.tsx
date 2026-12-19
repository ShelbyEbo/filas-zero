import { AnimatePresence, motion } from 'motion/react'
import { CalendarDays, CircleMinus, Clock, DoorOpen, IdCard, Search } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import { api, type GrupoPrioritario } from '../../api/client'
import { Bilhete } from '../../components/ilustracoes/Ilustracoes'
import { Cabecalho } from '../../components/LayoutProfissional'
import CorPrioridade from '../../components/CorPrioridade'
import { Avatar, Botao, Cartao, ErroBloco, Esqueleto, Estatisticas, Seleccao, TituloCartao, Vazio } from '../../components/ui'
import { cx } from '../../lib/cx'
import { mensagemErro } from '../../hooks/useFila'
import { useAvisos, useUnidade } from '../../lib/contextos'
import { comIdade, hora, primeiroNome } from '../../lib/formato'
import { GRUPOS_PRIORITARIOS } from '../../lib/vocabulario'
import type { EpisodioDetalhe, EpisodioFila } from '../../types'

const ORDEM_ESTADO: Record<string, number> = { em_consulta: 0, chamado: 0, triado: 1, presente: 2, marcado: 3, faltou: 4 }

function estadoBalcao(e: EpisodioFila) {
  switch (e.estado) {
    case 'triado':
    case 'chamado':
    case 'em_consulta':
      return { texto: { triado: 'Na fila', chamado: 'Chamado', em_consulta: 'Em consulta' }[e.estado], ponto: 'bg-tinta' }
    case 'presente':
      return { texto: 'Por triar', ponto: 'border-[1.5px] border-verde bg-white' }
    case 'marcado':
      return { texto: 'Por chegar', ponto: 'border-[1.5px] border-suave bg-white' }
    default:
      return { texto: 'Faltou', ponto: 'bg-linha' }
  }
}

export default function Balcao() {
  const { fila, erro, carregando, recarregar, unidadeId } = useUnidade()
  const navegar = useNavigate()
  const { avisar } = useAvisos()
  const [q, setQ] = useState('')
  const [encontrado, setEncontrado] = useState<EpisodioDetalhe | null>(null)
  const [aProcurar, setAProcurar] = useState(false)
  const [semResultado, setSemResultado] = useState(false)
  const [grupo, setGrupo] = useState<GrupoPrioritario | ''>('')
  const [aConfirmar, setAConfirmar] = useState(false)
  const [impresso, setImpresso] = useState<EpisodioFila | null>(null)

  const lista = useMemo(
    () =>
      (fila?.episodios ?? [])
        .filter((e) => e.estado in ORDEM_ESTADO)
        .sort(
          (a, b) =>
            ORDEM_ESTADO[a.estado] - ORDEM_ESTADO[b.estado] ||
            (a.posicao ?? 999) - (b.posicao ?? 999) ||
            (a.hora_marcada ?? a.hora_chegada ?? '').localeCompare(b.hora_marcada ?? b.hora_chegada ?? ''),
        ),
    [fila],
  )

  const eps = fila?.episodios ?? []
  const naUnidade = (e: EpisodioFila) => !['marcado', 'faltou', 'desistiu'].includes(e.estado)

  // Procura pelo BI, cédula ou senha, com uma pequena pausa enquanto escreve.
  useEffect(() => {
    const termo = q.trim()
    if (termo.length < 3) return
    const t = setTimeout(async () => {
      setAProcurar(true)
      try {
        const r = await api.procurarChegada(unidadeId, termo)
        setEncontrado(r[0] ?? null)
        setSemResultado(r.length === 0)
        setGrupo('')
      } catch (e) {
        avisar('Não foi possível procurar', 'erro', mensagemErro(e))
      } finally {
        setAProcurar(false)
      }
    }, 350)
    return () => clearTimeout(t)
  }, [q, unidadeId, avisar])

  const escolher = async (e: EpisodioFila) => {
    setQ(e.senha)
  }

  const confirmar = async () => {
    if (!encontrado) return
    setAConfirmar(true)
    try {
      const ep = await api.confirmarChegada(encontrado, grupo || null)
      setImpresso(ep)
      avisar(`Chegada confirmada: ${ep.senha}`, 'sucesso', `${primeiroNome(ep.nome)} entra na fila da triagem.`)
      setTimeout(() => window.print(), 300)
      setEncontrado(null)
      setQ('')
      recarregar()
    } catch (e) {
      avisar('Não foi possível confirmar', 'erro', mensagemErro(e))
    } finally {
      setAConfirmar(false)
    }
  }

  return (
    <>
      <Cabecalho
        titulo="Chegadas"
        accao={
          <Botao variante="menta" onClick={() => navegar('/balcao/novo')}>
            Registar sem marcação
          </Botao>
        }
      />

      <Estatisticas
        className="mb-5"
        itens={[
          { icone: CalendarDays, valor: fila ? eps.filter((e) => e.com_marcacao && naUnidade(e)).length : null, rotulo: 'com marcação' },
          { icone: DoorOpen, valor: fila ? eps.filter((e) => !e.com_marcacao && naUnidade(e)).length : null, rotulo: 'sem marcação' },
          { icone: Clock, valor: fila ? eps.filter((e) => e.estado === 'marcado').length : null, rotulo: 'por chegar' },
          { icone: CircleMinus, valor: fila ? eps.filter((e) => e.estado === 'faltou').length : null, rotulo: 'faltou' },
        ]}
      />

      <div className="grid gap-4 lg:grid-cols-[minmax(260px,320px)_1fr] lg:items-start">
        {/* Confirmar chegada */}
        <Cartao className="lg:sticky lg:top-6">
          <div className="p-4">
            <TituloCartao icone={IdCard}>Confirmar chegada</TituloCartao>
            <label className="mt-3 block">
              <span className="text-xs text-suave">Número do BI, da cédula ou senha</span>
              <span className="relative mt-1 block">
                <input
                  value={q}
                  onChange={(e) => {
                    setQ(e.target.value)
                    if (e.target.value.trim().length < 3) {
                      setEncontrado(null)
                      setSemResultado(false)
                    }
                  }}
                  className="h-10 w-full rounded-[4px] border border-linha bg-white pr-9 pl-3 text-sm outline-none transition focus:border-tinta focus:ring-3 focus:ring-menta/50"
                  placeholder="A097"
                />
                <Search className={cx('absolute top-3 right-3 size-4 text-suave', aProcurar && 'animate-pulse')} />
              </span>
            </label>
            {semResultado && !aProcurar && <p className="mt-2 text-xs text-suave">Nenhum registo encontrado. Pode registar sem marcação.</p>}
          </div>

          <AnimatePresence mode="popLayout">
            {encontrado && (
              <motion.div key={encontrado.id} initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}>
                <div className="recorte" />
                <div className="p-4">
                  <div className="text-xs text-suave">Senha</div>
                  <div className="font-titulo text-5xl leading-tight">{encontrado.senha}</div>
                  <div className="mt-1 flex items-center gap-2 text-sm">
                    <Avatar nome={encontrado.nome} grande /> {comIdade(encontrado.nome, encontrado.idade)}
                    {encontrado.idade !== null && encontrado.idade < 18 ? ' anos' : ''}
                  </div>
                  <dl className="mt-4 divide-y divide-linha text-sm">
                    {[
                      ['Hora marcada', encontrado.hora_marcada ? hora(encontrado.hora_marcada) : 'Sem marcação'],
                      ['Documento', encontrado.tipo_documento ?? '—'],
                      ['Acompanhante', encontrado.acompanhante ?? '—'],
                    ].map(([k, v]) => (
                      <div key={k} className="flex justify-between py-2">
                        <dt className="text-suave">{k}</dt>
                        <dd>{v}</dd>
                      </div>
                    ))}
                  </dl>
                  <Seleccao className="mt-2" rotulo="Atendimento prioritário" value={grupo} onChange={(e) => setGrupo(e.target.value as GrupoPrioritario | '')}>
                    <option value="">Nenhum (idoso conta pela idade)</option>
                    {GRUPOS_PRIORITARIOS.map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.nome}
                      </option>
                    ))}
                  </Seleccao>
                  <div className="mt-4 space-y-2">
                    <Botao className="w-full" onClick={confirmar} carregando={aConfirmar} disabled={encontrado.estado !== 'marcado'}>
                      {encontrado.estado === 'marcado' ? 'Confirmar e imprimir senha' : 'Já está na unidade'}
                    </Botao>
                    <Botao variante="contorno" className="w-full" onClick={() => navegar(`/balcao/novo?corrigir=${encontrado.id}`)}>
                      Corrigir dados
                    </Botao>
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </Cartao>

        {/* Lista do dia */}
        <div>
          {erro && !fila ? (
            <ErroBloco mensagem={erro} aoTentar={recarregar} />
          ) : carregando && !fila ? (
            <Cartao className="p-4">
              <Esqueleto linhas={8} />
            </Cartao>
          ) : lista.length === 0 ? (
            <Cartao>
              <Vazio icone={DoorOpen}>Ainda não há registos hoje.</Vazio>
            </Cartao>
          ) : (
            <>
              <Cartao className="hidden overflow-hidden lg:block">
                <table className="w-full text-sm">
                  <thead className="border-b-2 border-linha text-left text-xs text-suave">
                    <tr>
                      {['Senha', 'Nome', 'Marcação', 'Estado', 'Prioridade', 'Previsão'].map((c, i) => (
                        <th key={c} className={cx('px-3 py-2.5 font-normal', i === 5 && 'text-right')}>
                          {c}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    <AnimatePresence initial={false}>
                      {lista.map((e) => {
                        const est = estadoBalcao(e)
                        return (
                          <motion.tr
                            key={e.id}
                            layout
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            exit={{ opacity: 0 }}
                            onClick={() => escolher(e)}
                            className={cx('cursor-pointer border-b border-linha/70 transition-colors last:border-0 hover:bg-fundo/60', encontrado?.id === e.id && 'bg-seleccao')}
                          >
                            <td className="px-3 py-2 font-titulo text-[15px]">{e.senha}</td>
                            <td className="px-3 py-2">
                              <span className="flex items-center gap-2">
                                <Avatar nome={e.nome} /> {primeiroNome(e.nome)}
                              </span>
                            </td>
                            <td className="px-3 py-2">{e.com_marcacao ? hora(e.hora_marcada) : 'Sem marcação'}</td>
                            <td className="px-3 py-2">
                              <span className="flex items-center gap-2">
                                <span className={cx('size-2 rounded-full', est.ponto)} /> {est.texto}
                              </span>
                            </td>
                            <td className="px-3 py-2">{e.prioridade && <CorPrioridade prioridade={e.prioridade} forte={e.prioridade === 'vermelho' || e.prioridade === 'laranja'} />}</td>
                            <td className="px-3 py-2 text-right font-semibold">{e.prioridade === 'vermelho' ? 'Agora' : e.hora_prevista ? hora(e.hora_prevista) : ''}</td>
                          </motion.tr>
                        )
                      })}
                    </AnimatePresence>
                  </tbody>
                </table>
              </Cartao>

              <ul className="space-y-0 overflow-hidden rounded-[6px] border border-linha bg-white lg:hidden">
                {lista.map((e) => {
                  const est = estadoBalcao(e)
                  return (
                    <motion.li key={e.id} layout onClick={() => escolher(e)} className={cx('border-b border-linha p-3 last:border-0', encontrado?.id === e.id && 'bg-seleccao')}>
                      <div className="flex justify-between">
                        <span className="font-titulo">{e.senha}</span>
                        <span className="text-xs">{e.prioridade ? <CorPrioridade prioridade={e.prioridade} className="text-xs" /> : est.texto}</span>
                      </div>
                      <div className="mt-1 flex items-center justify-between text-sm">
                        <span className="flex items-center gap-2">
                          <Avatar nome={e.nome} /> {primeiroNome(e.nome)}
                        </span>
                        <span className="font-semibold">{e.prioridade === 'vermelho' ? 'Agora' : e.hora_prevista ? hora(e.hora_prevista) : ''}</span>
                      </div>
                      <div className="mt-1 text-xs text-suave">
                        {e.com_marcacao ? `Marcada às ${hora(e.hora_marcada)}` : 'Sem marcação'}
                        {est.texto === 'Na fila' ? ', na fila' : ''}
                      </div>
                    </motion.li>
                  )
                })}
              </ul>
            </>
          )}
        </div>
      </div>

      {impresso && (
        <div className="so-imprimir">
          <Bilhete senha={impresso.senha} hora={impresso.hora_prevista ? hora(impresso.hora_prevista) : hora(impresso.hora_marcada)} rotuloHora={impresso.hora_prevista ? 'Hora prevista' : 'Hora marcada'} />
        </div>
      )}
    </>
  )
}
