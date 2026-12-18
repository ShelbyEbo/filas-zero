import { Navigate, Outlet, useLocation } from 'react-router'
import { useSessao } from '../lib/contextos'
import { rotaDoPapel } from '../lib/navegacao'
import type { Papel } from '../types'

/** Só deixa entrar quem tem sessão e um dos papéis indicados. */
export default function RotaProtegida({ papeis }: { papeis: Papel[] }) {
  const { profissional } = useSessao()
  const local = useLocation()
  if (!profissional) return <Navigate to="/entrar" replace state={{ de: local.pathname }} />
  if (!papeis.includes(profissional.papel)) return <Navigate to={rotaDoPapel(profissional.papel)} replace />
  return <Outlet />
}
