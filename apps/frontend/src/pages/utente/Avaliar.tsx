import { AnimatePresence, motion } from 'motion/react'
import { Heart } from 'lucide-react'
import { useState } from 'react'
import { Link, Navigate, useParams } from 'react-router'
import { api } from '../../api/client'
import { Balao, Bilhete, Flutuar } from '../../components/ilustracoes/Ilustracoes'
import LayoutUtente from '../../components/LayoutUtente'
import { AreaTexto, Botao, Caixa, Opcao } from '../../components/ui'
import { mensagemErro } from '../../hooks/useFila'
import { lerCodigo } from '../../lib/navegacao'
import { MELHORAR, NOTAS } from '../../lib/vocabulario'

export default function Avaliar() {
  const { codigo } = useParams()
  const guardado = lerCodigo()
  if (!codigo && guardado) return <Navigate to={`/avaliar/${guardado}`} replace />
  if (!codigo) return <Navigate to="/senha" replace />
  return <Formulario codigo={codigo} />
}

function Formulario({ codigo }: { codigo: string }) {
  const [nota, setNota] = useState<number | null>(null)
  const [melhorar, setMelhorar] = useState<string[]>([])
  const [comentario, setComentario] = useState('')
  const [aEnviar, setAEnviar] = useState(false)
  const [enviado, setEnviado] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  const enviar = async () => {
    if (nota === null) return
    setAEnviar(true)
    setErro(null)
    try {
      await api.avaliar({ codigo_acesso: codigo, nota, melhorar, comentario: comentario.trim() })
      setEnviado(true)
    } catch (e) {
      setErro(mensagemErro(e))
    } finally {
      setAEnviar(false)
    }
  }

  return (
    <LayoutUtente
      titulo="Como correu?"
      subtitulo="A sua resposta é anónima e ajuda a melhorar a unidade."
      ilustracao={
        <div className="relative h-56 w-60">
          <Flutuar className="absolute top-0 left-0 w-40" atraso={0.5}>
            <Balao className="w-full" />
          </Flutuar>
          <Flutuar className="absolute right-0 bottom-0 rotate-6">
            <Bilhete senha="A099" hora="09:36" />
          </Flutuar>
        </div>
      }
    >
      <AnimatePresence mode="wait">
        {enviado ? (
          <motion.div key="obrigado" initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} className="rounded-[6px] border border-linha bg-white p-6 text-center">
            <motion.div initial={{ scale: 0 }} animate={{ scale: [0, 1.3, 1] }} transition={{ duration: 0.5 }}>
              <Heart className="mx-auto size-10 fill-menta text-tinta" strokeWidth={1.5} />
            </motion.div>
            <h2 className="mt-3 text-2xl">Obrigado</h2>
            <p className="mt-1 text-sm text-suave">A direcção vê só os totais da semana, sem nomes.</p>
            <Link to="/" className="mt-4 inline-block text-sm font-semibold underline-offset-2 hover:underline">
              Voltar ao início
            </Link>
          </motion.div>
        ) : (
          <motion.div key="form" exit={{ opacity: 0 }}>
            <h2 className="text-[28px]">Avaliar o atendimento</h2>
            <div className="mt-4 grid gap-2 sm:grid-cols-5">
              {NOTAS.map((n, i) => (
                <Opcao key={n} activa={nota === i + 1} onClick={() => setNota(i + 1)}>
                  {n}
                </Opcao>
              ))}
            </div>
            <h3 className="mt-5 text-[15px] font-semibold">O que pode melhorar?</h3>
            <div className="mt-2 grid grid-cols-2 gap-3">
              {MELHORAR.map((m) => (
                <Caixa key={m.id} rotulo={m.nome} checked={melhorar.includes(m.id)} onChange={(e) => setMelhorar((x) => (e.target.checked ? [...x, m.id] : x.filter((y) => y !== m.id)))} />
              ))}
            </div>
            <AreaTexto rotulo="Comentário, se quiser" className="mt-5" rows={4} maxLength={500} value={comentario} onChange={(e) => setComentario(e.target.value)} />
            <p className="mt-3 text-sm text-suave">Não escreva nomes nem dados de saúde.</p>
            {erro && <p className="mt-3 text-sm text-erro">{erro}</p>}
            <Botao className="mt-4 w-full" disabled={nota === null} carregando={aEnviar} onClick={enviar}>
              Enviar avaliação
            </Botao>
          </motion.div>
        )}
      </AnimatePresence>
    </LayoutUtente>
  )
}
