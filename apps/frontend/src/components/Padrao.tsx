import { useId } from 'react'
import { cx } from '../lib/cx'

/** Faixa de losangos (ou triângulos, no telemóvel) que fecha os painéis escuros. */
export default function Padrao({ tipo = 'losangos', className }: { tipo?: 'losangos' | 'triangulos'; className?: string }) {
  const id = useId()
  if (tipo === 'triangulos') {
    return (
      <svg className={cx('block h-4 w-full', className)} aria-hidden>
        <defs>
          <pattern id={id} width="22" height="16" patternUnits="userSpaceOnUse">
            <rect width="22" height="16" fill="#16222A" />
            <path d="M0 16 L11 3 L22 16 Z" fill="#3A4E59" />
            <path d="M3 16 L11 6.5 L19 16" fill="none" stroke="#A8E6CF" strokeWidth="1.6" />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill={`url(#${id})`} />
      </svg>
    )
  }
  return (
    <svg className={cx('block h-7 w-full', className)} aria-hidden>
      <defs>
        <pattern id={id} width="28" height="28" patternUnits="userSpaceOnUse">
          <rect width="28" height="28" fill="#3A4E59" />
          <path d="M0 0 L14 0 L0 14 Z M28 0 L14 0 L28 14 Z M0 28 L14 28 L0 14 Z M28 28 L14 28 L28 14 Z" fill="#16222A" />
          <path d="M14 2 L26 14 L14 26 L2 14 Z" fill="#EAF0F2" />
          <path d="M14 7 L21 14 L14 21 L7 14 Z" fill="#16222A" />
          <path d="M14 11 L17 14 L14 17 L11 14 Z" fill="#A8E6CF" />
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill={`url(#${id})`} />
    </svg>
  )
}
