import { motion } from 'motion/react'
import type { ReactNode } from 'react'
import { cx } from '../../lib/cx'

/** Movimento lento de "flutuar". Fica parado se o sistema pedir menos animação. */
export function Flutuar({ children, atraso = 0, amplitude = 6, className }: { children: ReactNode; atraso?: number; amplitude?: number; className?: string }) {
  return (
    <motion.div
      className={className}
      animate={{ y: [0, -amplitude, 0] }}
      transition={{ duration: 5.5, repeat: Infinity, ease: 'easeInOut', delay: atraso }}
    >
      {children}
    </motion.div>
  )
}

export function Bilhete({
  senha,
  hora,
  rotuloHora = 'Hora prevista',
  className,
  codigoBarras = true,
}: {
  senha: string
  hora: string
  rotuloHora?: string
  className?: string
  codigoBarras?: boolean
}) {
  return (
    <div className={cx('relative w-44 rounded-md border-2 border-tinta bg-white text-tinta shadow-[0_8px_24px_rgb(0_0_0/0.25)]', className)}>
      <div className="px-3 pt-2">
        <div className="text-[10px] text-suave">Senha</div>
        <div className="font-titulo text-[40px] leading-none">{senha}</div>
      </div>
      <div className="recorte mt-2 [--recorte-fundo:var(--color-tinta)]" />
      <div className="flex items-end justify-between px-3 pt-1.5 pb-2">
        <div>
          <div className="text-[9px] text-suave">{rotuloHora}</div>
          <div className="font-titulo text-lg leading-none">{hora}</div>
        </div>
        {codigoBarras && (
          <div
            className="h-6 w-14"
            style={{ backgroundImage: 'repeating-linear-gradient(90deg,#16222A 0 1px,transparent 1px 3px,#16222A 3px 5px,transparent 5px 6px)' }}
          />
        )}
      </div>
    </div>
  )
}

export function Relogio({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 120 120" className={className} aria-hidden>
      <circle cx="60" cy="60" r="56" fill="#A8E6CF" />
      <circle cx="60" cy="60" r="49" fill="#fff" stroke="#16222A" strokeWidth="2.5" />
      <path d="M60 60 L60 14 A46 46 0 0 1 104 50 Z" fill="#A8E6CF" />
      {Array.from({ length: 12 }, (_, i) => (
        <line key={i} x1="60" y1="16" x2="60" y2={i % 3 === 0 ? 24 : 20} stroke="#16222A" strokeWidth="2" transform={`rotate(${i * 30} 60 60)`} />
      ))}
      <g className="origin-[60px_60px] animate-[spin_60s_linear_infinite]">
        <line x1="60" y1="60" x2="60" y2="24" stroke="#16222A" strokeWidth="3" strokeLinecap="round" />
      </g>
      <line x1="60" y1="60" x2="40" y2="78" stroke="#16222A" strokeWidth="3.5" strokeLinecap="round" />
      <circle cx="60" cy="60" r="3.5" fill="#16222A" />
    </svg>
  )
}

export function Temperatura({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 150 110" className={className} aria-hidden>
      <rect x="1" y="1" width="148" height="108" rx="2" fill="#fff" stroke="#16222A" strokeWidth="1.5" />
      {Array.from({ length: 14 }, (_, i) => (
        <line key={`v${i}`} x1={10 + i * 10} y1="22" x2={10 + i * 10} y2="104" stroke="#C5D0D5" strokeWidth="0.6" />
      ))}
      {Array.from({ length: 9 }, (_, i) => (
        <line key={`h${i}`} x1="6" y1={24 + i * 10} x2="144" y2={24 + i * 10} stroke="#C5D0D5" strokeWidth="0.6" />
      ))}
      <text x="8" y="16" fontFamily="Bitter, serif" fontSize="11" fill="#16222A">
        Temperatura
      </text>
      <motion.polyline
        points="14,90 42,66 64,44 86,62 112,84 136,70"
        fill="none"
        stroke="#16222A"
        strokeWidth="2"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 1.6, ease: 'easeInOut', delay: 0.3 }}
      />
      {[
        [14, 90],
        [42, 66],
        [64, 44],
        [86, 62],
        [112, 84],
      ].map(([x, y]) => (
        <circle key={x} cx={x} cy={y} r="3.5" fill="#fff" stroke="#16222A" strokeWidth="1.5" />
      ))}
    </svg>
  )
}

export function TesteRapido({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 50 120" className={className} aria-hidden>
      <rect x="2" y="2" width="46" height="116" rx="10" fill="#A8E6CF" stroke="#16222A" strokeWidth="2" />
      <rect x="14" y="16" width="22" height="40" rx="4" fill="#fff" stroke="#16222A" strokeWidth="1.5" />
      <line x1="18" y1="28" x2="32" y2="28" stroke="#16222A" strokeWidth="2.5" />
      <motion.line
        x1="18"
        y1="42"
        x2="32"
        y2="42"
        stroke="#16222A"
        strokeWidth="2.5"
        initial={{ opacity: 0.1 }}
        animate={{ opacity: [0.1, 1, 1, 0.1] }}
        transition={{ duration: 4, repeat: Infinity, times: [0, 0.3, 0.8, 1] }}
      />
      <circle cx="25" cy="86" r="10" fill="#fff" stroke="#16222A" strokeWidth="1.5" />
      <circle cx="25" cy="86" r="4" fill="#16222A" />
    </svg>
  )
}

export function Calendario({ dia, mes, legenda, className }: { dia: number; mes: string; legenda?: string; className?: string }) {
  return (
    <div className={cx('relative w-36 rounded-md border-2 border-tinta bg-white text-center text-tinta shadow-[0_8px_24px_rgb(0_0_0/0.25)]', className)}>
      <div className="absolute -top-2 left-8 h-4 w-1.5 rounded-full border border-tinta bg-white" />
      <div className="absolute -top-2 right-8 h-4 w-1.5 rounded-full border border-tinta bg-white" />
      <div className="rounded-t-[4px] border-b-2 border-tinta bg-menta py-1.5 font-titulo text-[15px]">{mes}</div>
      <div className="font-titulo text-6xl leading-[1.1] font-normal">{dia}</div>
      {legenda && <div className="pb-2 font-titulo text-[11px]">{legenda}</div>}
    </div>
  )
}

export function Telemovel({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 110 200" className={className} aria-hidden>
      <rect x="2" y="2" width="106" height="196" rx="18" fill="#16222A" stroke="#0d151a" strokeWidth="3" />
      <rect x="14" y="18" width="82" height="64" rx="4" fill="#A8E6CF" />
      <text x="20" y="32" fontSize="9" fontFamily="Bitter, serif" fill="#16222A">Fila Zero</text>
      <text x="20" y="46" fontSize="8" fill="#16222A">1. Marcar</text>
      <text x="20" y="58" fontSize="8" fill="#16222A">2. Ver senha</text>
      <text x="20" y="70" fontSize="8" fill="#16222A">3. Urgência</text>
      <rect x="40" y="90" width="30" height="10" rx="5" fill="#A8E6CF" />
      {Array.from({ length: 12 }, (_, i) => (
        <rect key={i} x={18 + (i % 3) * 26} y={110 + Math.floor(i / 3) * 20} width="20" height="12" rx="6" fill="#3A4E59" />
      ))}
    </svg>
  )
}

export function Alerta({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 130 130" className={className} aria-hidden>
      <rect x="3" y="3" width="124" height="124" rx="10" fill="#fff" stroke="#16222A" strokeWidth="2.5" />
      <path d="M65 22 L112 104 L18 104 Z" fill="#C8102E" stroke="#16222A" strokeWidth="2" strokeLinejoin="round" />
      <rect x="60" y="48" width="10" height="34" rx="5" fill="#fff" />
      <circle cx="65" cy="92" r="5.5" fill="#fff" />
    </svg>
  )
}

export function Balao({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 160 120" className={className} aria-hidden>
      <path d="M8 6 H152 a4 4 0 0 1 4 4 V84 a4 4 0 0 1 -4 4 H56 L36 112 V88 H8 a4 4 0 0 1 -4 -4 V10 a4 4 0 0 1 4 -4 Z" fill="#A8E6CF" />
      {[28, 48, 66].map((y, i) => (
        <rect key={y} x="22" y={y} width={[112, 120, 80][i]} height="8" rx="4" fill="#fff" />
      ))}
    </svg>
  )
}

/** Composição da página inicial e do login: gráfico, relógio, senha e teste. */
export function ComposicaoEspera({ senha = 'A099', hora = '09:36', className }: { senha?: string; hora?: string; className?: string }) {
  return (
    <div className={cx('relative h-64 w-72', className)}>
      <Flutuar className="absolute top-2 left-0 w-40 -rotate-6" atraso={0.4}>
        <Temperatura className="w-full" />
      </Flutuar>
      <Flutuar className="absolute top-0 right-2 w-28" atraso={1.1} amplitude={4}>
        <Relogio className="w-full" />
      </Flutuar>
      <Flutuar className="absolute bottom-2 left-10 -rotate-3">
        <Bilhete senha={senha} hora={hora} />
      </Flutuar>
      <Flutuar className="absolute right-6 bottom-0 w-11 rotate-[18deg]" atraso={0.8} amplitude={5}>
        <TesteRapido className="w-full" />
      </Flutuar>
    </div>
  )
}
