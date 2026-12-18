import { motion } from 'motion/react'
import { Hospital } from 'lucide-react'
import { useNavigate } from 'react-router'
import { api } from '../../api/client'
import { Alerta, Bilhete, Flutuar } from '../../components/ilustracoes/Ilustracoes'
import LayoutUtente from '../../components/LayoutUtente'
import { Botao, Esqueleto } from '../../components/ui'
import { useCarregar } from '../../hooks/useFila'

export default function Urgencia() {
  const navegar = useNavigate()
  const unidades = useCarregar('urgencias', () => api.unidades({ urgencia: true }))
  const lista = [...(unidades.dados ?? [])].sort((a, b) => (a.distancia_km ?? 999) - (b.distancia_km ?? 999))
  const primeira = lista[0]

  const caminho = () => {
    if (!primeira) return
    const q = encodeURIComponent([primeira.nome, primeira.municipio].filter(Boolean).join(', '))
    window.open(`https://www.google.com/maps/search/?api=1&query=${q}`, '_blank', 'noopener')
  }

  return (
    <LayoutUtente
      titulo="Vá já à urgência"
      subtitulo="Não espere por marcação."
      semSimbolo
      ilustracao={
        <div className="relative h-48 w-60">
          <Flutuar className="absolute bottom-0 left-0 -rotate-6">
            <Bilhete senha="Já" hora="Agora" codigoBarras={false} />
          </Flutuar>
          <motion.div className="absolute top-0 right-0 w-32 rotate-3" animate={{ rotate: [3, -2, 3] }} transition={{ duration: 0.6, repeat: Infinity, repeatDelay: 2.5 }}>
            <Alerta className="w-full" />
          </motion.div>
        </div>
      }
    >
      <motion.div initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }} className="overflow-hidden rounded-[6px] border border-linha bg-white" role="alert">
        <div className="bg-vermelho px-4 py-3 text-sm font-semibold text-white">Os sinais que indicou precisam de atenção imediata</div>
        <div className="p-4">
          <p>Se não conseguir deslocar-se, peça ajuda a quem está perto.</p>
          <h2 className="mt-4 flex items-center gap-2 text-[15px] font-semibold">
            <Hospital className="size-4" /> Urgências mais próximas
          </h2>
          {unidades.erro ? (
            <p className="mt-3 text-sm text-erro">Não foi possível carregar a lista. Dirija-se à urgência mais próxima que conheça.</p>
          ) : !unidades.dados ? (
            <Esqueleto className="mt-3" linhas={2} />
          ) : (
            <ul className="mt-2">
              {lista.map((u, i) => (
                <motion.li key={u.id} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.1 + i * 0.08 }} className="flex justify-between border-t border-linha py-2.5 text-sm">
                  <span>
                    <span className="block font-semibold">{u.nome}</span>
                    <span className="text-suave">{u.urgencia_24h ? 'Urgência aberta 24 horas' : 'Urgência'}</span>
                  </span>
                  {u.distancia_km != null && <span>{u.distancia_km.toLocaleString('pt-PT')} km</span>}
                </motion.li>
              ))}
            </ul>
          )}
          {primeira && (
            <Botao className="mt-3 w-full" onClick={caminho}>
              Ver caminho para a {primeira.nome}
            </Botao>
          )}
        </div>
      </motion.div>
      <Botao variante="contorno" className="mt-4 w-full" onClick={() => navegar(-1)}>
        Enganei-me, voltar
      </Botao>
    </LayoutUtente>
  )
}
