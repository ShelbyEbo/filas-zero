import { animate, motion, useReducedMotion, type HTMLMotionProps } from 'motion/react'
import { useEffect, useRef, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'
import { AlertCircle, RotateCcw, type LucideIcon } from 'lucide-react'
import { inicial } from '../lib/formato'

const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ')
export { cx }

// ---------- Botões ----------
type Variante = 'escuro' | 'menta' | 'contorno' | 'perigo'
const VARIANTES: Record<Variante, string> = {
  escuro: 'bg-tinta text-white hover:bg-aco shadow-sm',
  menta: 'bg-menta text-tinta hover:bg-[#93dcbf] hover:shadow-md',
  contorno: 'bg-white border border-linha text-tinta hover:border-tinta',
  perigo: 'bg-white border border-erro/50 text-erro hover:bg-erro hover:text-white hover:border-erro',
}

export function Botao({
  variante = 'escuro',
  carregando = false,
  className,
  children,
  disabled,
  ...resto
}: ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Variante; carregando?: boolean }) {
  return (
    <button
      type="button"
      {...resto}
      disabled={disabled || carregando}
      className={cx(
        'relative inline-flex h-10 items-center justify-center gap-2 rounded-[4px] px-4 text-sm font-semibold',
        'transition-[background-color,border-color,color,box-shadow,transform] duration-150 active:scale-[.97]',
        'disabled:cursor-not-allowed disabled:opacity-50 disabled:active:scale-100',
        VARIANTES[variante],
        className,
      )}
    >
      {carregando && <Rodinha />}
      <span className={cx(carregando && 'opacity-70')}>{children}</span>
    </button>
  )
}

export function Rodinha({ className }: { className?: string }) {
  return <span className={cx('inline-block size-4 animate-spin rounded-full border-2 border-current border-r-transparent', className)} aria-hidden />
}

/** Botão de escolha (Para mim / Para outra pessoa, Não / Sim, notas, prioridades). */
export function Opcao({
  activa,
  className,
  children,
  ...resto
}: ButtonHTMLAttributes<HTMLButtonElement> & { activa: boolean }) {
  return (
    <button
      type="button"
      aria-pressed={activa}
      {...resto}
      className={cx(
        'relative rounded-[4px] border px-3 py-2.5 text-left text-sm transition duration-150 active:scale-[.98]',
        activa ? 'border-tinta bg-seleccao font-semibold ring-1 ring-tinta' : 'border-linha bg-white hover:border-suave',
        className,
      )}
    >
      {children}
    </button>
  )
}

// ---------- Formulários ----------
const CAMPO =
  'mt-1 w-full rounded-[4px] border border-linha bg-white px-3 text-sm text-tinta outline-none transition placeholder:text-suave/60 focus:border-tinta focus:ring-3 focus:ring-menta/50 disabled:bg-fundo'

export function Campo({ rotulo, className, ...resto }: InputHTMLAttributes<HTMLInputElement> & { rotulo: string }) {
  return (
    <label className={cx('block', className)}>
      <span className="text-xs text-suave">{rotulo}</span>
      <input {...resto} className={cx(CAMPO, 'h-10')} />
    </label>
  )
}

export function Seleccao({
  rotulo,
  className,
  children,
  ...resto
}: SelectHTMLAttributes<HTMLSelectElement> & { rotulo: string }) {
  return (
    <label className={cx('block', className)}>
      <span className="text-xs text-suave">{rotulo}</span>
      <select {...resto} className={cx(CAMPO, 'h-10 pr-8')}>
        {children}
      </select>
    </label>
  )
}

export function AreaTexto({ rotulo, className, ...resto }: TextareaHTMLAttributes<HTMLTextAreaElement> & { rotulo: string }) {
  return (
    <label className={cx('block', className)}>
      <span className="text-xs text-suave">{rotulo}</span>
      <textarea {...resto} className={cx(CAMPO, 'min-h-20 py-2')} />
    </label>
  )
}

export function Caixa({ rotulo, className, ...resto }: InputHTMLAttributes<HTMLInputElement> & { rotulo: ReactNode }) {
  return (
    <label className={cx('flex items-start gap-2 text-sm select-none', className)}>
      <input type="checkbox" {...resto} className="mt-0.5 size-4 shrink-0 accent-tinta transition active:scale-90" />
      <span>{rotulo}</span>
    </label>
  )
}

// ---------- Cartões ----------
export function Cartao({ className, children, ...resto }: HTMLMotionProps<'div'>) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: 'easeOut' }}
      {...resto}
      className={cx('rounded-[6px] border border-linha bg-white', className)}
    >
      {children}
    </motion.div>
  )
}

export function TituloCartao({ icone: Icone, children, className }: { icone?: LucideIcon; children: ReactNode; className?: string }) {
  return (
    <h3 className={cx('flex items-center gap-2 text-[15px] font-semibold', className)}>
      {Icone && <Icone className="size-4 text-suave" strokeWidth={1.8} />}
      {children}
    </h3>
  )
}

export function Avatar({ nome, grande = false }: { nome: string; grande?: boolean }) {
  return (
    <span
      className={cx(
        'grid shrink-0 place-items-center rounded-full bg-menta/80 font-titulo text-tinta',
        grande ? 'size-8 text-sm' : 'size-6 text-[11px]',
      )}
      aria-hidden
    >
      {inicial(nome)}
    </span>
  )
}

// ---------- Números ----------
export function NumeroAnimado({ valor, className }: { valor: number; className?: string }) {
  const ref = useRef<HTMLSpanElement>(null)
  const anterior = useRef(0)
  const reduzir = useReducedMotion()
  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (reduzir) {
      el.textContent = String(valor)
      anterior.current = valor
      return
    }
    const controlo = animate(anterior.current, valor, {
      duration: 0.6,
      ease: 'easeOut',
      onUpdate: (v) => (el.textContent = String(Math.round(v))),
    })
    anterior.current = valor
    return () => controlo.stop()
  }, [valor, reduzir])
  return (
    <span ref={ref} className={className}>
      {valor}
    </span>
  )
}

export interface DadoEstatistica {
  icone: LucideIcon
  valor: number | null
  depois?: string
  antes?: string
  rotulo: string
}

export function Estatisticas({ itens, className }: { itens: DadoEstatistica[]; className?: string }) {
  return (
    <div className={cx('grid grid-cols-2 gap-y-4 lg:grid-cols-4', className)}>
      {itens.map((d, i) => (
        <motion.div
          key={d.rotulo}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: i * 0.06 }}
          className={cx('flex items-center gap-3 px-1 lg:px-5', i % 2 === 1 && 'border-l border-linha pl-4', i > 0 && 'lg:border-l lg:border-linha', i === 0 && 'lg:pl-0')}
        >
          <span className="grid size-9 shrink-0 place-items-center rounded-full bg-menta/70">
            <d.icone className="size-4" strokeWidth={1.8} />
          </span>
          <div className="min-w-0">
            <div className="font-titulo text-[28px] leading-none">
              {d.valor === null ? (
                <span className="text-suave">—</span>
              ) : (
                <>
                  {d.antes}
                  <NumeroAnimado valor={d.valor} />
                  {d.depois}
                </>
              )}
            </div>
            <div className="mt-1 text-xs leading-tight text-suave">{d.rotulo}</div>
          </div>
        </motion.div>
      ))}
    </div>
  )
}

// ---------- Estados ----------
export function Esqueleto({ linhas = 4, className }: { linhas?: number; className?: string }) {
  return (
    <div className={cx('space-y-3', className)} aria-busy aria-label="A carregar">
      {Array.from({ length: linhas }, (_, i) => (
        <div key={i} className="h-9 animate-pulse rounded bg-linha/50" style={{ animationDelay: `${i * 90}ms` }} />
      ))}
    </div>
  )
}

export function ErroBloco({ mensagem, aoTentar }: { mensagem: string; aoTentar?: () => void }) {
  return (
    <Cartao className="flex flex-col items-start gap-3 border-erro/30 p-5" role="alert">
      <div className="flex items-start gap-2 text-sm text-erro">
        <AlertCircle className="mt-0.5 size-4 shrink-0" />
        <span>{mensagem}</span>
      </div>
      {aoTentar && (
        <Botao variante="contorno" onClick={aoTentar}>
          <RotateCcw className="size-4" /> Tentar de novo
        </Botao>
      )}
    </Cartao>
  )
}

export function Vazio({ icone: Icone, children }: { icone: LucideIcon; children: ReactNode }) {
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex flex-col items-center gap-2 px-4 py-10 text-center text-sm text-suave">
      <Icone className="size-7 text-linha" strokeWidth={1.5} />
      {children}
    </motion.div>
  )
}

export function EstadoLigacao({ ligado }: { ligado: boolean }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-suave" title={ligado ? 'Recebe as mudanças em tempo real' : 'A tentar voltar a ligar'}>
      <span className={cx('size-2 rounded-full', ligado ? 'animate-pulsar bg-verde' : 'bg-linha')} />
      {ligado ? 'Ao vivo' : 'A ligar…'}
    </span>
  )
}
