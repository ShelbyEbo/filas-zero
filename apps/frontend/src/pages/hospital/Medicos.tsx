import { AnimatePresence, motion } from 'motion/react'
import { Building2, Clock, MessageSquare, Plus, Stethoscope } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { api } from '../../api/client'
import { Cabecalho } from '../../components/LayoutProfissional'
import { Avatar, Botao, Caixa, Campo, Cartao, ErroBloco, Esqueleto, Estatisticas, Seleccao, TituloCartao } from '../../components/ui'
import { cx } from '../../lib/cx'
import { mensagemErro, useCarregar } from '../../hooks/useFila'
import { useAvisos, useUnidade } from '../../lib/contextos'
import { ESTADOS_PROFISSIONAL } from '../../lib/vocabulario'
import type { EstadoProfissional, Profissional } from '../../types'
import { EstadoMedico } from './Direccao'

const FORM = {
  nome: '',
  numero_ordem: '',
  especialidade: '',
  consultorio: '',
  horario_inicio: '08:00',
  horario_fim: '16:00',
  telefone: '',
  email: '',
  pode_autorizar: true,
  conta_previsao: true,
}

const horario = (m: Profissional) => (m.estado === 'convite_enviado' && m.disponivel_desde ? `Desde ${m.disponivel_desde}` : m.horario_inicio ? `${m.horario_inicio} às ${m.horario_fim}` : '—')

export default function Medicos() {
  const { unidadeId, fila, recarregar: recarregarFila } = useUnidade()
  const { avisar } = useAvisos()
  const lista = useCarregar(`profissionais:${unidadeId}`, () => api.profissionais(unidadeId))
  const unidade = useCarregar(`unidade:${unidadeId}`, () => api.unidade(unidadeId))
  const [f, setF] = useState(FORM)
  const [aGuardar, setAGuardar] = useState(false)
  const [novoId, setNovoId] = useState<number | null>(null)
  const formRef = useRef<HTMLFormElement>(null)

  const medicos = (lista.dados ?? []).filter((p) => p.papel === 'medico')
  const conta = (e: EstadoProfissional) => (lista.dados ? medicos.filter((m) => m.estado === e).length : null)
  const especialidades = unidade.dados?.especialidades ?? []
  const consultorios = unidade.dados?.consultorios ?? []

  const mudar = <K extends keyof typeof FORM>(k: K, v: (typeof FORM)[K]) => setF((x) => ({ ...x, [k]: v }))

  const submeter = async (ev: FormEvent) => {
    ev.preventDefault()
    setAGuardar(true)
    try {
      const p = await api.cadastrarProfissional({ ...f, unidade_id: unidadeId })
      setNovoId(p.id)
      avisar(`${p.nome} cadastrado`, 'sucesso', 'O convite foi enviado por email.')
      setF(FORM)
      lista.recarregar()
    } catch (e) {
      avisar('Não foi possível cadastrar', 'erro', mensagemErro(e))
    } finally {
      setAGuardar(false)
    }
  }

  const mudarEstado = async (m: Profissional, estado: EstadoProfissional) => {
    try {
      await api.estadoProfissional(m.id, estado)
      avisar(`${m.nome}: ${ESTADOS_PROFISSIONAL[estado].toLowerCase()}`, 'sucesso', 'A hora prevista da fila foi recalculada.')
      lista.recarregar()
      recarregarFila()
    } catch (e) {
      avisar('Não foi possível mudar o estado', 'erro', mensagemErro(e))
    }
  }

  return (
    <>
      <Cabecalho
        titulo="Médicos"
        subtitulo={fila?.unidade.nome}
        accao={
          <Botao variante="menta" className="lg:hidden" onClick={() => formRef.current?.scrollIntoView({ behavior: 'smooth' })}>
            Cadastrar médico
          </Botao>
        }
      />
      <Estatisticas
        className="mb-5"
        itens={[
          { icone: Stethoscope, valor: conta('activo'), rotulo: 'activos na fila' },
          { icone: Building2, valor: conta('noutro_servico'), rotulo: 'noutro serviço' },
          { icone: Clock, valor: conta('em_pausa'), rotulo: 'em pausa' },
          { icone: MessageSquare, valor: conta('convite_enviado'), rotulo: 'convite enviado' },
        ]}
      />

      <div className="grid gap-4 lg:grid-cols-[1fr_300px] lg:items-start">
        <div>
          {lista.erro && !lista.dados ? (
            <ErroBloco mensagem={lista.erro} aoTentar={lista.recarregar} />
          ) : !lista.dados ? (
            <Cartao className="p-4">
              <Esqueleto linhas={5} />
            </Cartao>
          ) : (
            <Cartao className="overflow-hidden">
              <table className="w-full text-sm">
                <thead className="hidden border-b-2 border-linha text-left text-xs text-suave md:table-header-group">
                  <tr>
                    {['Médico', 'Especialidade', 'Local', 'Horário', 'Estado'].map((c, i) => (
                      <th key={c} className={cx('px-3 py-2.5 font-normal', i === 4 && 'text-right')}>
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  <AnimatePresence initial={false}>
                    {medicos.map((m) => (
                      <motion.tr
                        key={m.id}
                        layout
                        initial={{ opacity: 0, backgroundColor: '#A8E6CF' }}
                        animate={{ opacity: 1, backgroundColor: novoId === m.id ? '#E6F7F0' : 'rgba(255,255,255,0)' }}
                        transition={{ duration: 1.4 }}
                        className="border-b border-linha/70 last:border-0"
                      >
                        <td className="px-3 py-2.5">
                          <span className="flex items-center gap-2 font-semibold">
                            <Avatar nome={m.nome} /> {m.nome}
                          </span>
                          <span className="mt-1 block text-xs text-suave md:hidden">
                            {m.especialidade}, {m.consultorio}, {horario(m)}
                          </span>
                        </td>
                        <td className="hidden px-3 py-2.5 md:table-cell">{m.especialidade}</td>
                        <td className="hidden px-3 py-2.5 md:table-cell">{m.consultorio}</td>
                        <td className="hidden px-3 py-2.5 text-suave md:table-cell">{horario(m)}</td>
                        <td className="px-3 py-2.5 text-right">
                          {m.estado === 'convite_enviado' ? (
                            <span className="inline-flex justify-end">
                              <EstadoMedico estado={m.estado} />
                            </span>
                          ) : (
                            <label className="relative inline-flex cursor-pointer items-center justify-end">
                              <EstadoMedico estado={m.estado} />
                              <select
                                aria-label={`Estado de ${m.nome}`}
                                value={m.estado}
                                onChange={(e) => mudarEstado(m, e.target.value as EstadoProfissional)}
                                className="absolute inset-0 cursor-pointer opacity-0"
                              >
                                {(['activo', 'noutro_servico', 'em_pausa'] as const).map((e) => (
                                  <option key={e} value={e}>
                                    {ESTADOS_PROFISSIONAL[e]}
                                  </option>
                                ))}
                              </select>
                            </label>
                          )}
                        </td>
                      </motion.tr>
                    ))}
                  </AnimatePresence>
                </tbody>
              </table>
            </Cartao>
          )}
          <p className="mt-3 text-sm text-suave">Só os médicos activos contam para a hora prevista. Se um entrar em pausa, a fila recalcula-se logo. Toque no estado para o mudar.</p>
        </div>

        <Cartao className="lg:sticky lg:top-6">
          <form ref={formRef} onSubmit={submeter} className="scroll-mt-20">
            <div className="space-y-3 p-4">
              <TituloCartao icone={Plus}>Cadastrar médico</TituloCartao>
              <Campo rotulo="Nome completo" required value={f.nome} onChange={(e) => mudar('nome', e.target.value)} />
              <Campo rotulo="Número na Ordem dos Médicos" required inputMode="numeric" value={f.numero_ordem} onChange={(e) => mudar('numero_ordem', e.target.value)} />
              {especialidades.length ? (
                <Seleccao rotulo="Especialidade" required value={f.especialidade} onChange={(e) => mudar('especialidade', e.target.value)}>
                  <option value="">Escolher</option>
                  {especialidades.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </Seleccao>
              ) : (
                <Campo rotulo="Especialidade" required value={f.especialidade} onChange={(e) => mudar('especialidade', e.target.value)} />
              )}
              {consultorios.length ? (
                <Seleccao rotulo="Consultório" required value={f.consultorio} onChange={(e) => mudar('consultorio', e.target.value)}>
                  <option value="">Escolher</option>
                  {consultorios.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </Seleccao>
              ) : (
                <Campo rotulo="Consultório" required value={f.consultorio} onChange={(e) => mudar('consultorio', e.target.value)} />
              )}
              <div className="grid grid-cols-2 gap-3">
                <Campo rotulo="Entrada" type="time" required value={f.horario_inicio} onChange={(e) => mudar('horario_inicio', e.target.value)} />
                <Campo rotulo="Saída" type="time" required value={f.horario_fim} onChange={(e) => mudar('horario_fim', e.target.value)} />
              </div>
              <Campo rotulo="Telefone" type="tel" value={f.telefone} onChange={(e) => mudar('telefone', e.target.value)} />
              <Campo rotulo="Email" type="email" required value={f.email} onChange={(e) => mudar('email', e.target.value)} />
              <Caixa rotulo="Pode autorizar exames" checked={f.pode_autorizar} onChange={(e) => mudar('pode_autorizar', e.target.checked)} />
              <Caixa rotulo="Conta para a previsão da fila" checked={f.conta_previsao} onChange={(e) => mudar('conta_previsao', e.target.checked)} />
            </div>
            <div className="recorte" />
            <div className="space-y-2 p-4">
              <p className="text-sm text-suave">O médico recebe um convite e escolhe a própria palavra-passe.</p>
              <Botao type="submit" className="w-full" carregando={aGuardar}>
                Cadastrar e enviar convite
              </Botao>
              <Botao variante="contorno" className="w-full" onClick={() => setF(FORM)}>
                Cancelar
              </Botao>
            </div>
          </form>
        </Cartao>
      </div>
    </>
  )
}
