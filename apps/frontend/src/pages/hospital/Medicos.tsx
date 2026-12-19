import { AnimatePresence, motion } from 'motion/react'
import { Building2, Clock, MessageSquare, Plus, Stethoscope } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { api } from '../../api/client'
import { Cabecalho } from '../../components/LayoutProfissional'
import { Avatar, Botao, Campo, Cartao, ErroBloco, Esqueleto, Estatisticas, Seleccao, TituloCartao } from '../../components/ui'
import { cx } from '../../lib/cx'
import { mensagemErro, useCarregar } from '../../hooks/useFila'
import { useAvisos, useUnidade } from '../../lib/contextos'
import { ESTADOS_PROFISSIONAL, nomeEspecialidade } from '../../lib/vocabulario'
import type { EstadoProfissional, Profissional } from '../../types'
import { EstadoMedico } from './Direccao'

const FORM = {
  nome: '',
  especialidade: '',
  consultorio: '',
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
  const [credenciais, setCredenciais] = useState<{ nome: string; utilizador: string; palavra_passe: string } | null>(null)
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
      setCredenciais({ nome: p.nome, utilizador: p.utilizador, palavra_passe: p.palavra_passe_temporaria })
      avisar(`${p.nome} cadastrado`, 'sucesso', 'Entregue-lhe o utilizador e a palavra-passe temporária.')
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
              {especialidades.length ? (
                <Seleccao rotulo="Especialidade" required value={f.especialidade} onChange={(e) => mudar('especialidade', e.target.value)}>
                  <option value="">Escolher</option>
                  {especialidades.map((s) => (
                    <option key={s} value={s}>
                      {nomeEspecialidade(s)}
                    </option>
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
            </div>
            <div className="recorte" />
            <div className="space-y-2 p-4">
              {credenciais && (
                <div className="rounded-[4px] bg-seleccao p-3 text-sm" role="status">
                  <div className="font-semibold">Entregue a {credenciais.nome}:</div>
                  <div className="mt-1">
                    Utilizador <strong className="font-titulo">{credenciais.utilizador}</strong>
                  </div>
                  <div>
                    Palavra-passe <strong className="font-titulo tracking-wider">{credenciais.palavra_passe}</strong>
                  </div>
                  <div className="mt-1 text-xs text-suave">Só aparece agora. Fica activo e conta já para a previsão.</div>
                </div>
              )}
              <p className="text-sm text-suave">Recebe um utilizador e uma palavra-passe temporária para entregar ao médico.</p>
              <Botao type="submit" className="w-full" carregando={aGuardar}>
                Cadastrar médico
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
