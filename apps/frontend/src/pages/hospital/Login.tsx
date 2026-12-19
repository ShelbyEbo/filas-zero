import { motion } from 'motion/react'
import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { ComposicaoEspera } from '../../components/ilustracoes/Ilustracoes'
import Padrao from '../../components/Padrao'
import { Logo } from '../../components/Zelo'
import { Botao, Campo } from '../../components/ui'
import { mensagemErro } from '../../hooks/useFila'
import { useSessao } from '../../lib/contextos'
import { rotaDoPapel } from '../../lib/navegacao'

export default function Login() {
  const { entrar, profissional } = useSessao()
  const navegar = useNavigate()
  const de = (useLocation().state as { de?: string } | null)?.de
  const [email, setEmail] = useState('')
  const [palavraPasse, setPalavraPasse] = useState('')
  const [erro, setErro] = useState<string | null>(null)
  const [tentativa, setTentativa] = useState(0)
  const [aEntrar, setAEntrar] = useState(false)

  if (profissional) return <Navigate to={de ?? rotaDoPapel(profissional.papel)} replace />

  const submeter = async (ev: FormEvent) => {
    ev.preventDefault()
    setAEntrar(true)
    setErro(null)
    try {
      const s = await entrar(email.trim(), palavraPasse)
      navegar(de ?? rotaDoPapel(s.profissional.papel), { replace: true })
    } catch (e) {
      setErro(mensagemErro(e))
      setTentativa((t) => t + 1)
    } finally {
      setAEntrar(false)
    }
  }

  return (
    <div className="min-h-dvh bg-fundo lg:grid lg:grid-cols-[minmax(300px,30%)_1fr]">
      <aside className="fundo-grelha flex flex-col text-white lg:sticky lg:top-0 lg:h-dvh">
        <Link to="/" className="px-4 pt-4 text-menta lg:px-8 lg:pt-8">
          <Logo altura={32} />
        </Link>
        <motion.h1 initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} className="px-4 pt-1 pb-3 text-2xl leading-tight lg:mt-16 lg:px-8 lg:text-[40px]">
          A espera também serve para cuidar.
        </motion.h1>
        <div className="mt-auto hidden justify-center pb-6 lg:flex">
          <ComposicaoEspera />
        </div>
        <p className="hidden px-8 pb-5 text-sm text-white/85 lg:block">Acesso para profissionais</p>
        <Padrao className="hidden lg:block" />
        <Padrao tipo="triangulos" className="lg:hidden" />
      </aside>

      <main className="grid place-items-center px-4 py-12">
        <motion.form
          key={tentativa}
          onSubmit={submeter}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className={`w-full max-w-sm space-y-4 ${tentativa ? 'animate-tremer' : ''}`}
        >
          <h2 className="text-[28px]">Entrar</h2>
          <Campo rotulo="Utilizador" autoComplete="username" autoCapitalize="none" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="medico1" />
          <Campo rotulo="Palavra-passe" type="password" autoComplete="current-password" required value={palavraPasse} onChange={(e) => setPalavraPasse(e.target.value)} />
          {erro && (
            <p role="alert" className="text-sm text-erro">
              {erro}
            </p>
          )}
          <Botao type="submit" className="w-full" carregando={aEntrar}>
            Entrar
          </Botao>
          <p className="text-sm text-suave">Sem conta? Peça à direcção da unidade.</p>
        </motion.form>
      </main>
    </div>
  )
}
