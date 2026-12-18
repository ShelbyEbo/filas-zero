import { motion } from 'motion/react'
import { hora } from '../lib/formato'
import type { Sugestao, TipoExame } from '../types'
import { TesteRapido } from './ilustracoes/Ilustracoes'
import { Botao } from './ui'

/** "Dá tempo para o teste de malária": o sistema sugere, o enfermeiro pede, o médico autoriza. */
export default function SugestaoExame({
  sugestao,
  tipos,
  tipo,
  aoMudarTipo,
  aoPedir,
  aPedir,
}: {
  sugestao: Sugestao
  tipos: TipoExame[]
  tipo: string
  aoMudarTipo: (t: string) => void
  aoPedir: () => void
  aPedir: boolean
}) {
  // Só se mostram os exames que também cabem no tempo até à consulta.
  const cabem = tipos.filter((t) => t.duracao_min + t.margem_min <= sugestao.minutos_ate_consulta)
  const escolhido = tipos.find((t) => t.tipo === tipo)
  const nome = (escolhido?.nome ?? sugestao.nome).toLowerCase()

  return (
    <motion.div
      initial={{ opacity: 0, height: 0, marginTop: 0 }}
      animate={{ opacity: 1, height: 'auto', marginTop: 20 }}
      exit={{ opacity: 0, height: 0, marginTop: 0 }}
      transition={{ duration: 0.3, ease: 'easeOut' }}
      className="overflow-hidden"
    >
      <div className="rounded-[4px] bg-menta/90 p-4">
        <div className="flex items-start gap-3">
          <motion.div initial={{ rotate: -20, scale: 0.6 }} animate={{ rotate: 0, scale: 1 }} transition={{ type: 'spring', stiffness: 300, damping: 14, delay: 0.15 }}>
            <TesteRapido className="h-9 w-4" />
          </motion.div>
          <div>
            <h3 className="text-[17px] leading-snug font-semibold">Dá tempo para o {nome}</h3>
            <p className="text-sm">
              Se o médico autorizar até às <strong>{hora(sugestao.autorizar_ate)}</strong>, o resultado chega antes da consulta das{' '}
              {hora(sugestao.consulta_as)}.
            </p>
          </div>
        </div>
        <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-end">
          <label className="block flex-1">
            <span className="text-xs">Exame</span>
            <select
              value={tipo}
              onChange={(e) => aoMudarTipo(e.target.value)}
              className="mt-1 h-10 w-full rounded-[4px] border border-tinta/20 bg-white px-3 text-sm outline-none focus:ring-3 focus:ring-white/70"
            >
              {(cabem.length ? cabem : [{ tipo: sugestao.tipo, nome: sugestao.nome }]).map((t) => (
                <option key={t.tipo} value={t.tipo}>
                  {t.nome}
                </option>
              ))}
            </select>
          </label>
          <Botao onClick={aoPedir} carregando={aPedir}>
            Pedir autorização ao médico
          </Botao>
        </div>
      </div>
    </motion.div>
  )
}
