import { AnimatePresence, motion } from 'motion/react'
import { BellRing, Check } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { api } from '../../api/client'
import { Bilhete } from '../../components/ilustracoes/Ilustracoes'
import { Cabecalho } from '../../components/LayoutProfissional'
import { Botao, Caixa, Campo, Cartao, Opcao, Seleccao } from '../../components/ui'
import { cx } from '../../lib/cx'
import { mensagemErro, useCarregar } from '../../hooks/useFila'
import { useAvisos, useUnidade } from '../../lib/contextos'
import { hora } from '../../lib/formato'
import { DOCUMENTOS, TEXTO_SINAIS_PERIGO } from '../../lib/vocabulario'
import type { EpisodioFila } from '../../types'

const VAZIO = {
  nome: '',
  telefone: '',
  data_nascimento: '',
  tipo_documento: DOCUMENTOS[0],
  numero_documento: '',
  gravida: false,
  idoso: false,
  deficiencia: false,
  sinal_perigo: false,
}

export default function NovoRegisto() {
  const { unidadeId, recarregar } = useUnidade()
  const { avisar } = useAvisos()
  const navegar = useNavigate()
  const [params] = useSearchParams()
  const corrigir = params.get('corrigir') ? Number(params.get('corrigir')) : null

  const [f, setF] = useState(VAZIO)
  const [aGuardar, setAGuardar] = useState(false)
  const [registado, setRegistado] = useState<(EpisodioFila & { codigo_acesso?: string | null }) | null>(null)
  const proxima = useCarregar(`senha:${unidadeId}:${registado?.id ?? ''}`, () => api.proximaSenha(unidadeId))

  // "Corrigir dados" vem do balcão com o episódio: preenche o que já se sabe.
  const existente = useCarregar(corrigir ? `ep:${corrigir}` : null, () => api.episodio(corrigir!))
  useEffect(() => {
    const e = existente.dados
    if (!e) return
    // eslint-disable-next-line react-hooks/set-state-in-effect -- preencher uma vez com os dados vindos da API
    setF((x) => ({
      ...x,
      nome: e.nome,
      telefone: e.telefone ?? '',
      data_nascimento: e.data_nascimento ?? '',
      tipo_documento: e.tipo_documento ?? x.tipo_documento,
      gravida: false,
      idoso: false,
      deficiencia: e.especial,
    }))
  }, [existente.dados])

  const mudar = <K extends keyof typeof VAZIO>(k: K, v: (typeof VAZIO)[K]) => setF((x) => ({ ...x, [k]: v }))

  const submeter = async (ev: FormEvent) => {
    ev.preventDefault()
    setAGuardar(true)
    try {
      const ep = await api.registar({ ...f, unidade_id: unidadeId, episodio_id: corrigir ?? undefined })
      setRegistado(ep)
      recarregar()
      if (f.sinal_perigo) avisar(`${ep.senha}: chame já o enfermeiro`, 'urgente', 'Sinal de perigo indicado no balcão. Diga-o ao enfermeiro: a senha só sobe na fila depois da triagem.')
      else avisar(corrigir ? 'Dados corrigidos' : `Senha ${ep.senha} registada`, 'sucesso')
      if (!corrigir) setTimeout(() => window.print(), 300)
    } catch (e) {
      avisar('Não foi possível registar', 'erro', mensagemErro(e))
    } finally {
      setAGuardar(false)
    }
  }

  const novo = () => {
    setRegistado(null)
    setF(VAZIO)
    if (corrigir) navegar('/balcao/novo')
  }

  return (
    <>
      <Cabecalho titulo={corrigir ? 'Corrigir dados' : 'Novo registo'} subtitulo={corrigir ? 'Os dados ficam guardados no mesmo episódio' : 'Para quem chega sem marcação'} />

      <form onSubmit={submeter} className="grid gap-4 lg:grid-cols-[1fr_300px] lg:items-start">
        <Cartao className="space-y-6 p-5">
          <section>
            <h2 className="mb-3 text-[15px] font-semibold">Quem é</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <Campo rotulo="Nome completo" required value={f.nome} onChange={(e) => mudar('nome', e.target.value)} autoComplete="off" />
              <Campo rotulo="Telefone, se tiver" type="tel" value={f.telefone} onChange={(e) => mudar('telefone', e.target.value)} />
              <Campo rotulo="Data de nascimento" type="date" required value={f.data_nascimento} onChange={(e) => mudar('data_nascimento', e.target.value)} />
              <Seleccao rotulo="Documento" value={f.tipo_documento} onChange={(e) => mudar('tipo_documento', e.target.value)}>
                {DOCUMENTOS.map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </Seleccao>
              {f.tipo_documento !== 'Sem documento' && (
                <Campo
                  className="sm:col-span-2"
                  rotulo={corrigir ? 'Número do documento (deixe vazio para manter)' : 'Número do documento'}
                  required={!corrigir}
                  value={f.numero_documento}
                  onChange={(e) => mudar('numero_documento', e.target.value)}
                />
              )}
            </div>
          </section>

          <section>
            <h2 className="mb-3 text-[15px] font-semibold">Atendimento prioritário</h2>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <Caixa rotulo="Grávida" checked={f.gravida} onChange={(e) => mudar('gravida', e.target.checked)} />
              <Caixa rotulo="Idoso" checked={f.idoso} onChange={(e) => mudar('idoso', e.target.checked)} />
              <Caixa rotulo="Pessoa com deficiência" checked={f.deficiencia} onChange={(e) => mudar('deficiencia', e.target.checked)} />
            </div>
          </section>

          <section>
            <h2 className="text-[15px] font-semibold">Há algum sinal de perigo agora?</h2>
            <p className="mt-1 mb-3 text-sm text-suave">{TEXTO_SINAIS_PERIGO}</p>
            <div className="grid grid-cols-2 gap-3">
              <Opcao activa={!f.sinal_perigo} onClick={() => mudar('sinal_perigo', false)}>
                Não
              </Opcao>
              <Opcao activa={f.sinal_perigo} onClick={() => mudar('sinal_perigo', true)} className={cx(f.sinal_perigo && '!border-vermelho !bg-vermelho/10 !ring-vermelho')}>
                Sim, chamar enfermeiro
              </Opcao>
            </div>
            <AnimatePresence>
              {f.sinal_perigo && (
                <motion.p initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} className="mt-3 flex items-center gap-2 overflow-hidden text-sm text-erro">
                  <BellRing className="size-4 animate-pulsar" /> Chame já o enfermeiro para a triagem: este aviso não lhe chega sozinho.
                </motion.p>
              )}
            </AnimatePresence>
          </section>
        </Cartao>

        <Cartao className="lg:sticky lg:top-6">
          <AnimatePresence mode="wait">
            {registado ? (
              <motion.div key="feito" initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0 }} className="p-5 text-center">
                <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ type: 'spring', stiffness: 400, damping: 15 }} className="mx-auto grid size-10 place-items-center rounded-full bg-menta">
                  <Check className="size-5" />
                </motion.span>
                <div className="mt-3 text-xs text-suave">Senha</div>
                <div className="font-titulo text-6xl leading-tight">{registado.senha}</div>
                <p className="mt-2 text-sm text-suave">{registado.nome} entra na fila da triagem.</p>
                {registado.codigo_acesso && (
                  <p className="mt-2 text-sm">
                    Código para acompanhar no telemóvel: <strong className="font-titulo tracking-wider">{registado.codigo_acesso}</strong>
                  </p>
                )}
                <Botao className="mt-4 w-full" onClick={novo}>
                  Registar outra pessoa
                </Botao>
                <Botao variante="contorno" className="mt-2 w-full" onClick={() => navegar('/balcao')}>
                  Voltar às chegadas
                </Botao>
              </motion.div>
            ) : (
              <motion.div key="form" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                <div className="p-5">
                  <div className="text-xs text-suave">{corrigir ? 'Senha' : 'Próxima senha'}</div>
                  <div className="font-titulo text-6xl leading-tight">
                    {corrigir ? existente.dados?.senha ?? '…' : proxima.dados?.senha ?? <span className="text-linha">…</span>}
                  </div>
                </div>
                <div className="recorte" />
                <div className="space-y-3 p-5">
                  <p className="text-sm">A senha entra na mesma fila de quem tem marcação. A ordem é decidida na triagem.</p>
                  <Botao type="submit" className="w-full" carregando={aGuardar}>
                    {corrigir ? 'Guardar correcção' : 'Registar e imprimir senha'}
                  </Botao>
                  <Botao variante="contorno" className="w-full" onClick={() => navegar('/balcao')}>
                    Cancelar
                  </Botao>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </Cartao>
      </form>

      {registado && (
        <div className="so-imprimir">
          <Bilhete senha={registado.senha} hora={hora(registado.hora_chegada)} rotuloHora="Chegada" />
        </div>
      )}
    </>
  )
}
