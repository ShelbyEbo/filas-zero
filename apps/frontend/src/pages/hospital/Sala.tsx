import { AnimatePresence, motion } from 'motion/react'
import { Volume2 } from 'lucide-react'
import { useRef, useState } from 'react'
import { useParams } from 'react-router'
import { api } from '../../api/client'
import Padrao from '../../components/Padrao'
import { Logo } from '../../components/Zelo'
import { useCanal, useCarregar, useRelogio } from '../../hooks/useFila'

/** Ecrã da sala de espera: só a senha e o consultório, nunca o nome nem o motivo. */
export default function Sala() {
  const { unidadeId } = useParams()
  const unidades = useCarregar(unidadeId || import.meta.env.VITE_UNIDADE_ID ? null : 'unidades', () => api.unidades())
  const padrao = unidades.dados?.find((u) => u.nivel === 2) ?? unidades.dados?.[0]
  const id = Number(unidadeId ?? import.meta.env.VITE_UNIDADE_ID ?? padrao?.id ?? 0)
  if (!id) return <div className="grid min-h-dvh place-items-center bg-tinta text-white/70">{unidades.erro ?? 'A carregar…'}</div>
  return <EcraSala id={id} />
}

function EcraSala({ id }: { id: number }) {
  const sala = useCarregar(`sala:${id}`, () => api.sala(id))
  const relogio = useRelogio(sala.dados?.agora)
  const [som, setSom] = useState(false)
  const audio = useRef<AudioContext | null>(null)

  const tocar = () => {
    const ctx = audio.current
    if (!ctx) return
    // Dois tons curtos, como uma campainha suave.
    ;[880, 660].forEach((f, i) => {
      const o = ctx.createOscillator()
      const g = ctx.createGain()
      o.frequency.value = f
      g.gain.setValueAtTime(0.0001, ctx.currentTime + i * 0.25)
      g.gain.exponentialRampToValueAtTime(0.25, ctx.currentTime + i * 0.25 + 0.02)
      g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + i * 0.25 + 0.5)
      o.connect(g).connect(ctx.destination)
      o.start(ctx.currentTime + i * 0.25)
      o.stop(ctx.currentTime + i * 0.25 + 0.55)
    })
  }

  useCanal('sala', id, (e) => {
    if (e.tipo === 'UtenteChamado' && som) tocar()
    sala.recarregar()
  })

  const activarSom = () => {
    audio.current = new AudioContext()
    setSom(true)
    tocar()
  }

  const d = sala.dados
  return (
    <div className="flex min-h-dvh flex-col bg-tinta text-white">
      <header className="flex items-center justify-between px-5 pt-5 lg:px-10 lg:pt-8">
        <span className="text-menta">
          <Logo altura={44} />
        </span>
        <div className="flex items-center gap-4">
          {!som && (
            <button onClick={activarSom} className="flex items-center gap-1.5 rounded border border-white/20 px-2 py-1 text-xs text-white/70 transition hover:border-white/60 hover:text-white">
              <Volume2 className="size-3.5" /> Activar som
            </button>
          )}
          <span className="font-titulo text-2xl tabular-nums lg:text-3xl">{relogio ? relogio.toLocaleTimeString('pt-PT', { hour: '2-digit', minute: '2-digit' }) : '--:--'}</span>
        </div>
      </header>

      {sala.erro && !d ? (
        <p className="m-auto px-6 text-center text-white/70">Sem ligação ao servidor. A tentar de novo…</p>
      ) : (
        <main className="grid flex-1 gap-6 px-5 py-6 lg:grid-cols-[1.35fr_1fr] lg:gap-10 lg:px-10">
          <AnimatePresence mode="popLayout">
            {d?.actual ? (
              <motion.section
                key={`${d.actual.senha}-${d.actual.chamado_em}`}
                initial={{ opacity: 0, scale: 0.92, rotateX: -25 }}
                animate={{ opacity: 1, scale: [0.92, 1.03, 1], rotateX: 0 }}
                exit={{ opacity: 0, scale: 0.95, transition: { duration: 0.25 } }}
                transition={{ duration: 0.6, ease: 'easeOut' }}
                className="flex flex-col justify-center rounded-[6px] bg-menta px-6 py-8 text-tinta lg:px-10"
                aria-live="assertive"
              >
                <span className="text-xl lg:text-2xl">Senha</span>
                <motion.span
                  className="font-titulo text-[96px] leading-none lg:text-[clamp(120px,14vw,220px)]"
                  animate={{ opacity: [1, 0.55, 1, 0.55, 1] }}
                  transition={{ duration: 2.2, delay: 0.5 }}
                >
                  {d.actual.senha}
                </motion.span>
                <span className="mt-3 font-titulo text-3xl lg:text-4xl">{d.actual.consultorio}</span>
              </motion.section>
            ) : (
              <motion.section key="vazio" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="grid place-items-center rounded-[6px] border border-white/15 p-10 text-center text-white/60">
                {d ? 'Ainda ninguém foi chamado.' : 'A carregar…'}
              </motion.section>
            )}
          </AnimatePresence>

          <section className="flex flex-col">
            <h2 className="border-b border-white/15 pb-3 font-texto text-lg">Chamadas anteriores</h2>
            <ul>
              <AnimatePresence initial={false}>
                {d?.anteriores.slice(0, 4).map((c) => (
                  <motion.li
                    key={`${c.senha}-${c.chamado_em}`}
                    layout
                    initial={{ opacity: 0, y: -16 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    className="flex items-center justify-between border-b border-white/15 py-3"
                  >
                    <span className="font-titulo text-3xl">{c.senha}</span>
                    <span className="text-lg">{c.consultorio}</span>
                  </motion.li>
                ))}
              </AnimatePresence>
            </ul>
            <div className="mt-6 lg:mt-auto">
              <h2 className="font-texto text-lg">A seguir</h2>
              <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1">
                <AnimatePresence initial={false}>
                  {d?.a_seguir.slice(0, 4).map((s) => (
                    <motion.span key={s} layout initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="font-titulo text-3xl">
                      {s}
                    </motion.span>
                  ))}
                </AnimatePresence>
              </div>
            </div>
          </section>
        </main>
      )}

      <p className="px-5 pb-4 text-sm text-white/85 lg:px-10">Um caso mais urgente pode passar à frente. A sua hora é actualizada no telemóvel.</p>
      <Padrao />
    </div>
  )
}
