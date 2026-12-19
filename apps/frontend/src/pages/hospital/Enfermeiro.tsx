import { AnimatePresence, motion } from 'motion/react'
import { Activity, Check, UserRoundCheck } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router'
import { api, type DadosTriagem } from '../../api/client'
import BarraSinal from '../../components/BarraSinal'
import { PontoPrioridade } from '../../components/CorPrioridade'
import { Cabecalho } from '../../components/LayoutProfissional'
import SugestaoExame from '../../components/SugestaoExame'
import { Avatar, Botao, Caixa, Cartao, ErroBloco, Esqueleto, TituloCartao, Vazio } from '../../components/ui'
import { cx } from '../../lib/cx'
import { mensagemErro, useCarregar } from '../../hooks/useFila'
import { useAvisos, useUnidade } from '../../lib/contextos'
import { comIdade, hora, minutosEntre, ordinal, PRIORIDADES, TEXTO_AVISO, urgente } from '../../lib/formato'
import { SINAIS_PERIGO } from '../../lib/vocabulario'
import type { Prioridade, ResultadoTriagem } from '../../types'

const FORM_VAZIO = { temperatura: '', oxigenio: '', pulso: '', peso: '', sinais: [] as string[], nenhum: false, prioridade: null as Prioridade | null }

const num = (s: string) => (s.trim() === '' ? null : Number(s.replace(',', '.')))

export default function Enfermeiro() {
  const { fila, erro, carregando, recarregar, unidadeId } = useUnidade()
  const { avisar } = useAvisos()
  const [params, setParams] = useSearchParams()
  const pedido = params.get('episodio') ? Number(params.get('episodio')) : null

  const porTriar = useMemo(
    () =>
      (fila?.episodios ?? [])
        .filter((e) => e.estado === 'presente')
        .sort((a, b) => Number(!!b.aviso) - Number(!!a.aviso) || (a.hora_chegada ?? '').localeCompare(b.hora_chegada ?? '')),
    [fila],
  )
  const seleccionadoId = pedido ?? porTriar[0]?.id ?? null
  const ep = fila?.episodios.find((e) => e.id === seleccionadoId) ?? null
  const reavaliacao = ep?.estado === 'triado'

  // Em reavaliação, começa com a triagem anterior.
  const detalhe = useCarregar(reavaliacao && ep ? `ep:${ep.id}` : null, () => api.episodio(ep!.id))
  const tipos = useCarregar('tipos-exame', api.tiposExame)

  const [form, setForm] = useState({ ...FORM_VAZIO, para: null as number | null })
  // Mudou o utente: limpa o formulário (ou preenche com a triagem anterior).
  const t = detalhe.dados?.triagem
  if (ep && form.para !== ep.id && (!reavaliacao || t !== undefined)) {
    setForm({
      para: ep.id,
      temperatura: t?.temperatura?.toString().replace('.', ',') ?? '',
      oxigenio: t?.oxigenio?.toString() ?? '',
      pulso: t?.pulso?.toString() ?? '',
      peso: t?.peso?.toString() ?? '',
      sinais: t?.sinais_perigo ?? [],
      nenhum: !!t && t.sinais_perigo.length === 0,
      prioridade: t?.prioridade ?? null,
    })
  }

  const dados: DadosTriagem | null = form.prioridade
    ? {
        prioridade: form.prioridade,
        sinais_perigo: form.sinais,
        temperatura: num(form.temperatura),
        oxigenio: num(form.oxigenio),
        pulso: num(form.pulso),
        peso: num(form.peso),
      }
    : null
  const chaveSimular = ep && dados ? JSON.stringify([ep.id, dados]) : null

  // Antes de guardar, a API diz a posição, a hora e se "dá tempo".
  const [previa, setPrevia] = useState<{ chave: string; r: ResultadoTriagem } | null>(null)
  useEffect(() => {
    if (!chaveSimular) return
    const [id, d] = JSON.parse(chaveSimular) as [number, DadosTriagem]
    const temp = setTimeout(() => {
      api.simularTriagem(id, d).then(
        (r) => setPrevia({ chave: chaveSimular, r }),
        () => setPrevia(null),
      )
    }, 250)
    return () => clearTimeout(temp)
  }, [chaveSimular])
  const resultado = previa && previa.chave === chaveSimular ? previa.r : null
  const sugestao = resultado?.sugestao && !urgente(form.prioridade) ? resultado.sugestao : null

  const [tipoExame, setTipoExame] = useState<string | null>(null)
  const tipoEscolhido = tipoExame && sugestao ? tipoExame : (sugestao?.tipo ?? '')

  const [aGuardar, setAGuardar] = useState<'triagem' | 'exame' | null>(null)
  const [aChamar, setAChamar] = useState(false)

  const guardar = async (comExame: boolean) => {
    if (!ep || !dados) return
    setAGuardar(comExame ? 'exame' : 'triagem')
    try {
      const r = await api.triagem(ep.id, dados)
      if (comExame && tipoEscolhido) {
        await api.pedirExame(ep.id, tipoEscolhido)
        avisar(`${ep.senha} na fila, ${ordinal(r.posicao)} lugar`, 'sucesso', `Pedido enviado ao médico. Autorizar até às ${hora(sugestao?.autorizar_ate)}.`)
      } else {
        avisar(`${ep.senha} na fila, ${ordinal(r.posicao)} lugar`, urgente(dados.prioridade) ? 'urgente' : 'sucesso', `Previsão ${hora(r.hora_prevista)}.`)
      }
      setTipoExame(null)
      setParams({})
      recarregar()
    } catch (e) {
      avisar('Não foi possível guardar a triagem', 'erro', mensagemErro(e))
    } finally {
      setAGuardar(null)
    }
  }

  const chamarProximo = async () => {
    setAChamar(true)
    try {
      const e = await api.chamarProximo(unidadeId, 'triagem')
      if (e) {
        setParams({ episodio: String(e.id) })
        avisar(`${e.senha} chamado para a triagem`, 'info')
      } else avisar('Não há ninguém por triar', 'info')
      recarregar()
    } catch (e) {
      avisar('Não foi possível chamar', 'erro', mensagemErro(e))
    } finally {
      setAChamar(false)
    }
  }

  const alternarSinal = (id: string, sim: boolean) =>
    setForm((f) => ({ ...f, nenhum: false, sinais: sim ? [...f.sinais, id] : f.sinais.filter((s) => s !== id) }))

  const comPerigo = form.sinais.length > 0
  const minutosDesde = (iso: string | null) => (iso && fila ? Math.max(0, minutosEntre(iso, fila.agora)) : null)

  return (
    <>
      <Cabecalho
        titulo="Triagem"
        accao={
          <Botao variante="menta" onClick={chamarProximo} carregando={aChamar}>
            Chamar próximo
          </Botao>
        }
      />

      {erro && !fila ? (
        <ErroBloco mensagem={erro} aoTentar={recarregar} />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[220px_1fr] lg:items-start">
          {/* Por triar */}
          <Cartao className="overflow-hidden">
            <TituloCartao className="px-4 pt-4 pb-3">Por triar</TituloCartao>
            {carregando && !fila ? (
              <Esqueleto className="p-4" linhas={3} />
            ) : porTriar.length === 0 ? (
              <Vazio icone={UserRoundCheck}>Ninguém à espera de triagem.</Vazio>
            ) : (
              <ul>
                <AnimatePresence initial={false}>
                  {porTriar.map((e) => (
                    <motion.li key={e.id} layout initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 20, height: 0 }}>
                      <button
                        onClick={() => setParams({ episodio: String(e.id) })}
                        className={cx('flex w-full items-center gap-3 border-t border-linha px-4 py-3 text-left transition-colors hover:bg-fundo/60', seleccionadoId === e.id && 'bg-seleccao')}
                      >
                        <Avatar nome={e.nome} grande />
                        <span className="min-w-0 flex-1 leading-tight">
                          <span className="block font-titulo">{e.senha}</span>
                          <span className="text-xs text-suave">{comIdade(e.nome, e.idade)}</span>
                        </span>
                        {e.aviso ? (
                          <span className="text-xs font-semibold text-erro">{TEXTO_AVISO[e.aviso]}</span>
                        ) : (
                          <span className="text-xs text-suave">{minutosDesde(e.hora_chegada)} min</span>
                        )}
                      </button>
                    </motion.li>
                  ))}
                </AnimatePresence>
              </ul>
            )}
          </Cartao>

          {/* Ficha de triagem */}
          <AnimatePresence mode="wait">
            {!ep ? (
              <Cartao key="nada">
                <Vazio icone={Activity}>Escolha um utente da lista ou chame o próximo.</Vazio>
              </Cartao>
            ) : (
              <Cartao key={ep.id} className="p-4 lg:p-5">
                <div className="flex flex-col gap-2 border-b border-linha pb-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex items-center gap-3">
                    <span className="font-titulo text-[40px] leading-none">{ep.senha}</span>
                    <span className="flex items-center gap-2 text-sm">
                      <Avatar nome={ep.nome} grande /> {comIdade(ep.nome, ep.idade)}
                    </span>
                  </div>
                  <span className="text-xs text-suave">
                    {reavaliacao ? 'Reavaliação. ' : ''}Chegou às {hora(ep.hora_chegada)}, {ep.com_marcacao ? `marcada às ${hora(ep.hora_marcada)}` : 'sem marcação'}
                  </span>
                </div>

                <div className="mt-4">
                  <h3 className="text-sm font-semibold">Queixas</h3>
                  <p className="text-sm">{ep.queixas || 'Sem queixas registadas.'}</p>
                </div>

                <h3 className="mt-5 flex items-center gap-2 text-sm font-semibold">
                  <Activity className="size-4" /> Sinais vitais
                </h3>
                <div className="mt-2 grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-4">
                  {(
                    [
                      ['temperatura', 'Temperatura (°C)'],
                      ['oxigenio', 'Oxigénio (%)'],
                      ['pulso', 'Pulso (bpm)'],
                      ['peso', 'Peso (kg)'],
                    ] as const
                  ).map(([k, rotulo]) => (
                    <label key={k} className="block">
                      <span className="text-xs text-suave">{rotulo}</span>
                      <input
                        inputMode="decimal"
                        value={form[k]}
                        onChange={(e) => setForm((f) => ({ ...f, [k]: e.target.value }))}
                        className="mt-1 h-10 w-full rounded-[4px] border border-linha px-3 text-sm outline-none transition focus:border-tinta focus:ring-3 focus:ring-menta/50"
                      />
                      {k !== 'peso' && <BarraSinal sinal={k} valor={num(form[k])} className="mt-2.5" />}
                    </label>
                  ))}
                </div>

                <h3 className="mt-5 text-sm font-semibold">Sinais de perigo</h3>
                <div className="mt-2 grid grid-cols-2 gap-2.5 md:grid-cols-3">
                  {SINAIS_PERIGO.map((s) => (
                    <Caixa key={s.id} rotulo={s.nome} checked={form.sinais.includes(s.id)} onChange={(e) => alternarSinal(s.id, e.target.checked)} />
                  ))}
                  <Caixa rotulo="Nenhum" checked={form.nenhum} onChange={(e) => setForm((f) => ({ ...f, nenhum: e.target.checked, sinais: e.target.checked ? [] : f.sinais }))} />
                </div>

                <h3 className="mt-5 text-sm font-semibold">Prioridade</h3>
                <div className="mt-2 grid gap-2 md:grid-cols-5">
                  {PRIORIDADES.map((p) => (
                    <motion.button
                      key={p.id}
                      type="button"
                      whileTap={{ scale: 0.96 }}
                      aria-pressed={form.prioridade === p.id}
                      onClick={() => setForm((f) => ({ ...f, prioridade: p.id }))}
                      className={cx(
                        'flex items-center justify-between rounded-[4px] border px-3 py-2 text-left text-sm transition md:block',
                        form.prioridade === p.id ? 'border-tinta bg-seleccao font-semibold ring-1 ring-tinta' : 'border-linha bg-white hover:border-suave',
                        comPerigo && !urgente(p.id) && 'opacity-60',
                      )}
                    >
                      <span className="flex items-center gap-2">
                        <PontoPrioridade prioridade={p.id} /> {p.nome}
                      </span>
                      <span className="text-xs font-normal text-suave md:mt-1 md:block">{p.alvo}</span>
                    </motion.button>
                  ))}
                </div>
                {comPerigo && form.prioridade && !urgente(form.prioridade) && (
                  <p className="mt-2 text-sm text-erro">Com sinais de perigo, a prioridade costuma ser vermelha ou laranja.</p>
                )}

                <AnimatePresence>
                  {sugestao && (
                    <SugestaoExame
                      key="sugestao"
                      sugestao={sugestao}
                      tipos={tipos.dados ?? []}
                      tipo={tipoEscolhido}
                      aoMudarTipo={setTipoExame}
                      aoPedir={() => guardar(true)}
                      aPedir={aGuardar === 'exame'}
                    />
                  )}
                </AnimatePresence>

                <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <AnimatePresence mode="wait">
                    <motion.p key={resultado ? `${resultado.posicao}-${resultado.hora_prevista}` : 'vazio'} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className="text-sm">
                      {resultado ? (
                        form.prioridade === 'vermelho' ? (
                          <>
                            Vai <strong>directo ao médico</strong>. O médico recebe o alerta.
                          </>
                        ) : (
                          <>
                            Entra em <strong>{ordinal(resultado.posicao)} lugar</strong>. Previsão {hora(resultado.hora_prevista)}
                            {resultado.hora_limite ? `, limite ${hora(resultado.hora_limite)}` : ''}.
                          </>
                        )
                      ) : (
                        <span className="text-suave">{form.prioridade ? 'A calcular o lugar na fila…' : 'Escolha a prioridade para ver o lugar na fila.'}</span>
                      )}
                    </motion.p>
                  </AnimatePresence>
                  <Botao onClick={() => guardar(false)} disabled={!dados} carregando={aGuardar === 'triagem'}>
                    <Check className="size-4" /> {reavaliacao ? 'Guardar reavaliação' : 'Guardar e pôr na fila'}
                  </Botao>
                </div>
              </Cartao>
            )}
          </AnimatePresence>
        </div>
      )}
    </>
  )
}
