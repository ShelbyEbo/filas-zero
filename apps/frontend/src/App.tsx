import { lazy, Suspense } from 'react'
import { Link, Route, Routes } from 'react-router'
import LayoutProfissional from './components/LayoutProfissional'
import RotaProtegida from './components/RotaProtegida'
import Inicio from './pages/Inicio'

// Cada página só é descarregada quando é aberta: o telemóvel do utente não leva o código do hospital.
const Balcao = lazy(() => import('./pages/hospital/Balcao'))
const Demo = lazy(() => import('./pages/hospital/Demo'))
const Direccao = lazy(() => import('./pages/hospital/Direccao'))
const Enfermeiro = lazy(() => import('./pages/hospital/Enfermeiro'))
const FilaEnfermeiro = lazy(() => import('./pages/hospital/FilaEnfermeiro'))
const FilaMedico = lazy(() => import('./pages/hospital/FilaMedico'))
const Login = lazy(() => import('./pages/hospital/Login'))
const Medico = lazy(() => import('./pages/hospital/Medico'))
const Medicos = lazy(() => import('./pages/hospital/Medicos'))
const NovoRegisto = lazy(() => import('./pages/hospital/NovoRegisto'))
const Ontem = lazy(() => import('./pages/hospital/Ontem'))
const Pedidos = lazy(() => import('./pages/hospital/Pedidos'))
const Sala = lazy(() => import('./pages/hospital/Sala'))
const Avaliar = lazy(() => import('./pages/utente/Avaliar'))
const EscolherHora = lazy(() => import('./pages/utente/EscolherHora'))
const Marcar = lazy(() => import('./pages/utente/Marcar'))
const MinhaSenha = lazy(() => import('./pages/utente/MinhaSenha'))
const Urgencia = lazy(() => import('./pages/utente/Urgencia'))

export default function App() {
  return (
    <Suspense fallback={<div className="min-h-dvh bg-fundo" />}>
      <Routes>
        {/* Utente */}
        <Route path="/" element={<Inicio />} />
        <Route path="/marcar" element={<Marcar />} />
        <Route path="/marcar/hora" element={<EscolherHora />} />
        <Route path="/urgencia" element={<Urgencia />} />
        <Route path="/senha/:codigo?" element={<MinhaSenha />} />
        <Route path="/avaliar/:codigo?" element={<Avaliar />} />

        {/* Ecrãs abertos */}
        <Route path="/sala/:unidadeId?" element={<Sala />} />
        <Route path="/demo" element={<Demo />} />
        <Route path="/entrar" element={<Login />} />

        {/* Hospital: um só layout (e um só WebSocket) para todas as páginas */}
        <Route element={<RotaProtegida papeis={['balcao', 'enfermeiro', 'medico', 'direccao']} />}>
          <Route element={<LayoutProfissional />}>
            <Route element={<RotaProtegida papeis={['balcao']} />}>
              <Route path="/balcao" element={<Balcao />} />
              <Route path="/balcao/novo" element={<NovoRegisto />} />
            </Route>
            <Route element={<RotaProtegida papeis={['enfermeiro']} />}>
              <Route path="/enfermeiro" element={<Enfermeiro />} />
              <Route path="/enfermeiro/fila" element={<FilaEnfermeiro />} />
            </Route>
            <Route element={<RotaProtegida papeis={['medico']} />}>
              <Route path="/medico" element={<Medico />} />
              <Route path="/medico/fila" element={<FilaMedico />} />
              <Route path="/medico/pedidos" element={<Pedidos />} />
            </Route>
            <Route element={<RotaProtegida papeis={['direccao']} />}>
              <Route path="/direccao" element={<Direccao />} />
              <Route path="/direccao/medicos" element={<Medicos />} />
              <Route path="/direccao/ontem" element={<Ontem />} />
            </Route>
          </Route>
        </Route>

        <Route
          path="*"
          element={
            <div className="grid min-h-dvh place-items-center bg-fundo p-6 text-center">
              <div>
                <h1 className="text-4xl">Página não encontrada</h1>
                <Link to="/" className="mt-4 inline-block text-sm font-semibold underline">
                  Voltar ao início
                </Link>
              </div>
            </div>
          }
        />
      </Routes>
    </Suspense>
  )
}
