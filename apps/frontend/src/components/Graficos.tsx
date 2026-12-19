import { motion } from 'motion/react'
import { hora, passaDoLimite } from '../lib/formato'
import type { EpisodioFila, Painel } from '../types'
import { PontoPrioridade } from './CorPrioridade'
import { cx } from '../lib/cx'

const MINUTO = 60000

/** Uma linha por senha: ponto na hora prevista, traço na hora-limite. */
export function PrevisaoLimite({ episodios, agora }: { episodios: EpisodioFila[]; agora: string }) {
  const inicio = new Date(agora)
  inicio.setMinutes(inicio.getMinutes() < 30 ? 0 : 30, 0, 0)
  const t0 = inicio.getTime()
  const janela = 90 * MINUTO
  const x = (iso: string) => ((new Date(iso).getTime() - t0) / janela) * 100
  const marcas = [0, 30, 60, 90].map((m) => new Date(t0 + m * MINUTO).toISOString())

  return (
    <div>
      <div className="space-y-1.5">
        {episodios.map((e, i) => {
          if (!e.prioridade) return null
          const p = Math.min(100, Math.max(0, x(e.hora_prevista ?? agora)))
          const lRaw = x(e.hora_limite ?? e.hora_prevista ?? agora)
          const l = Math.min(100, Math.max(0, lRaw))
          const atrasado = passaDoLimite(e)
          return (
            <div key={e.id} className="grid grid-cols-[3.25rem_1rem_1fr] items-center gap-1 text-sm">
              <span className="font-semibold">{e.senha}</span>
              <PontoPrioridade prioridade={e.prioridade} />
              <div className="relative h-4">
                {!atrasado && (
                  <motion.div
                    className="absolute top-1/2 h-px -translate-y-1/2 bg-menta"
                    style={{ left: `${p}%`, width: `${Math.max(0, l - p)}%`, transformOrigin: 'left' }}
                    initial={{ scaleX: 0 }}
                    animate={{ scaleX: 1 }}
                    transition={{ duration: 0.6, delay: 0.1 + i * 0.05 }}
                  />
                )}
                <motion.span
                  className={cx('absolute top-1/2 h-3.5 w-0.5 -translate-y-1/2', atrasado ? 'bg-vermelho' : 'bg-tinta')}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1, left: `${l}%` }}
                  transition={{ delay: 0.3 + i * 0.05 }}
                  title={`Limite ${hora(e.hora_limite)}`}
                />
                {lRaw > 100 && <span className="absolute -top-3 right-0 text-[10px] text-suave">{hora(e.hora_limite)}</span>}
                <motion.span
                  className={cx('absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full', atrasado ? 'bg-vermelho' : 'bg-tinta')}
                  initial={{ scale: 0 }}
                  animate={{ scale: 1, left: `${p}%` }}
                  transition={{ type: 'spring', stiffness: 300, damping: 20, delay: i * 0.05 }}
                  title={`Previsão ${hora(e.hora_prevista)}`}
                />
              </div>
            </div>
          )
        })}
      </div>
      <div className="mt-2 grid grid-cols-[3.25rem_1rem_1fr] gap-1 text-[10px] text-suave">
        <span />
        <span />
        <div className="relative h-3">
          {marcas.map((m, i) => (
            <span key={m} className="absolute -translate-x-1/2" style={{ left: `${(i / 3) * 100}%` }}>
              {hora(m)}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}

/** Linha com área: chegadas por hora, com o pico assinalado. */
export function Chegadas({ dados, alto = 170, vazio = 'Sem chegadas registadas ontem.' }: { dados: Painel['chegadas_ontem']; alto?: number; vazio?: string }) {
  if (!dados.length) return <p className="py-8 text-center text-sm text-suave">{vazio}</p>
  const L = 320
  const H = alto
  const m = { e: 22, d: 8, t: 14, b: 18 }
  const maxY = Math.max(10, Math.ceil(Math.max(...dados.map((d) => d.total)) / 10) * 10)
  const px = (i: number) => m.e + (i / Math.max(1, dados.length - 1)) * (L - m.e - m.d)
  const py = (v: number) => m.t + (1 - v / maxY) * (H - m.t - m.b)
  const linha = dados.map((d, i) => `${i ? 'L' : 'M'}${px(i)},${py(d.total)}`).join(' ')
  const area = `${linha} L${px(dados.length - 1)},${py(0)} L${px(0)},${py(0)} Z`
  const pico = dados.reduce((a, d, i) => (d.total > dados[a].total ? i : a), 0)
  const ticks = [0, maxY / 3, (2 * maxY) / 3, maxY].map(Math.round)

  return (
    <svg viewBox={`0 0 ${L} ${H}`} className="w-full" role="img" aria-label={`Chegadas por hora. Pico de ${dados[pico].total} utentes às ${dados[pico].hora}h.`}>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={m.e} x2={L - m.d} y1={py(t)} y2={py(t)} stroke="#C5D0D5" strokeWidth="0.5" />
          <text x={m.e - 5} y={py(t) + 3} textAnchor="end" fontSize="8" fill="#455A66">
            {t}
          </text>
        </g>
      ))}
      {dados.map((d, i) => (
        <text key={d.hora} x={px(i)} y={H - 4} textAnchor="middle" fontSize="8" fill="#455A66">
          {d.hora}h
        </text>
      ))}
      <motion.path d={area} fill="#A8E6CF" fillOpacity="0.45" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.6, duration: 0.6 }} />
      <motion.path d={linha} fill="none" stroke="#16222A" strokeWidth="1.5" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.1, ease: 'easeInOut' }} />
      {dados.map((d, i) => (
        <motion.circle
          key={d.hora}
          cx={px(i)}
          cy={py(d.total)}
          r={i === pico ? 3.5 : 2.3}
          fill={i === pico ? '#16222A' : '#fff'}
          stroke="#16222A"
          strokeWidth="1"
          initial={{ scale: 0 }}
          animate={{ scale: 1 }}
          transition={{ delay: 0.2 + i * 0.08 }}
        >
          <title>{`${d.hora}h: ${d.total} utentes`}</title>
        </motion.circle>
      ))}
      <text x={px(pico) + 6} y={py(dados[pico].total) + 2} fontSize="9" fontWeight="600" fill="#16222A">
        {dados[pico].total} utentes
      </text>
    </svg>
  )
}

/** Barras horizontais: as duas etapas mais longas a escuro. */
export function TempoPorEtapa({ dados }: { dados: Painel['tempo_por_etapa'] }) {
  if (!dados.length) return <p className="py-8 text-center text-sm text-suave">Sem dados de ontem.</p>
  const max = Math.max(...dados.map((d) => d.minutos))
  const longas = [...dados].sort((a, b) => b.minutos - a.minutos).slice(0, 2).map((d) => d.etapa)
  return (
    <div className="space-y-2.5">
      {dados.map((d, i) => {
        const forte = longas.includes(d.etapa)
        return (
          <div key={d.etapa} className="grid grid-cols-[8.5rem_1fr] items-center gap-2 text-sm">
            <span className={cx(forte && 'font-semibold')}>{d.etapa}</span>
            <div className="flex items-center gap-2">
              <motion.div
                className={cx('h-2.5', forte ? 'bg-tinta' : 'bg-suave/50')}
                initial={{ width: 0 }}
                animate={{ width: `${(d.minutos / max) * 75}%` }}
                transition={{ duration: 0.7, delay: i * 0.07, ease: 'easeOut' }}
              />
              <span className={cx('text-xs whitespace-nowrap', forte && 'font-semibold')}>{d.minutos} min</span>
            </div>
          </div>
        )
      })}
    </div>
  )
}
