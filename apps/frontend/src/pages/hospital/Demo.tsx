import { RotateCcw } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { api } from '../../api/client'
import Padrao from '../../components/Padrao'
import { Botao } from '../../components/ui'
import { mensagemErro } from '../../hooks/useFila'
import { useAvisos } from '../../lib/contextos'

/** Repõe os dados do pitch (POST /demo/reiniciar): 09:00, a Josefa em 7.º lugar. */
export default function Demo() {
  const { avisar } = useAvisos()
  const [aRepor, setARepor] = useState(false)
  const repor = async () => {
    setARepor(true)
    try {
      await api.reiniciarDemo()
      avisar('Dados do pitch repostos', 'sucesso', 'Todos os ecrãs abertos já mostram o estado inicial.')
    } catch (e) {
      avisar('Não foi possível repor', 'erro', mensagemErro(e))
    } finally {
      setARepor(false)
    }
  }
  return (
    <div className="fundo-grelha flex min-h-dvh flex-col text-white">
      <main className="m-auto max-w-md space-y-4 px-6 text-center">
        <h1 className="text-4xl">Demonstração</h1>
        <p className="text-sm text-white/80">Volta às 09:00 com os utentes de exemplo. Os ecrãs abertos actualizam-se sozinhos.</p>
        <Botao variante="menta" onClick={repor} carregando={aRepor}>
          <RotateCcw className="size-4" /> Reiniciar a demonstração
        </Botao>
        <nav className="flex flex-wrap justify-center gap-x-4 gap-y-2 pt-4 text-sm text-menta">
          {[
            ['/', 'Início'],
            ['/entrar', 'Entrar'],
            ['/sala', 'Ecrã da sala'],
            ['/marcar', 'Marcar'],
          ].map(([p, t]) => (
            <Link key={p} to={p} className="underline-offset-2 hover:underline">
              {t}
            </Link>
          ))}
        </nav>
      </main>
      <Padrao />
    </div>
  )
}
