import { motion } from 'motion/react'
import { Accessibility, Globe, MessageSquare, Smartphone, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { Bilhete, Calendario, ComposicaoEspera, Flutuar, Relogio, Telemovel, Temperatura, TesteRapido } from '../components/ilustracoes/Ilustracoes'
import { NavegacaoUtente } from '../components/LayoutUtente'
import Padrao from '../components/Padrao'
import { Logo } from '../components/Zelo'
import { cx } from '../lib/cx'
import { lerCodigo } from '../lib/navegacao'

const aparecer = {
  initial: { opacity: 0, y: 24 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true, margin: '-60px' },
  transition: { duration: 0.5, ease: 'easeOut' },
} as const

const botao = 'inline-flex h-10 items-center justify-center rounded-[4px] px-4 text-sm font-semibold transition active:scale-[.97]'

export default function Inicio() {
  const codigo = lerCodigo()
  const minhaSenha = codigo ? `/senha/${codigo}` : '/senha'
  const hoje = new Date()

  return (
    <div className="min-h-dvh bg-white pb-16 lg:pb-0">
      {/* Topo */}
      <header className="fundo-grelha text-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4 lg:px-8">
          <span className="text-menta">
            <Logo altura={34} />
          </span>
          <nav className="flex items-center gap-6 text-sm">
            <a href="#como" className="hidden transition hover:text-menta lg:inline">Como funciona</a>
            <a href="#canais" className="hidden transition hover:text-menta lg:inline">Onde marcar</a>
            <Link to={minhaSenha} className="hidden transition hover:text-menta lg:inline">Ver a minha senha</Link>
            <Link to="/entrar" className={cx(botao, 'h-8 border border-white/70 px-3 text-xs hover:bg-white hover:text-tinta')}>
              Entrar
            </Link>
          </nav>
        </div>
        <div className="mx-auto grid max-w-6xl items-center gap-8 px-5 pt-4 pb-10 lg:grid-cols-2 lg:px-8 lg:pt-10 lg:pb-16">
          <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
            <h1 className="text-[38px] leading-[1.05] lg:text-6xl">A espera também serve para cuidar.</h1>
            <p className="mt-4 max-w-md text-sm text-white/85 lg:text-base">
              Marque a consulta, saiba a sua hora e adiante o teste enquanto espera. Quem é grave passa sempre primeiro.
            </p>
            <div className="mt-6 flex flex-col gap-2 sm:flex-row">
              <Link to="/marcar" className={cx(botao, 'bg-menta text-tinta hover:shadow-[0_0_0_4px_rgb(168_230_207/0.3)]')}>
                Marcar consulta
              </Link>
              <Link to={minhaSenha} className={cx(botao, 'border border-white/70 hover:bg-white hover:text-tinta')}>
                Ver a minha senha
              </Link>
            </div>
          </motion.div>
          <motion.div initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.6, delay: 0.15 }} className="flex justify-center">
            <ComposicaoEspera className="scale-90 sm:scale-110" />
          </motion.div>
        </div>
        <Padrao />
      </header>

      {/* Sinais de perigo */}
      <div className="bg-vermelho text-white">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-5 py-3 sm:flex-row sm:items-center sm:justify-between lg:px-8">
          <p className="flex items-start gap-2 text-sm">
            <TriangleAlert className="mt-0.5 size-4 shrink-0 animate-pulsar" />
            <span>
              <strong>Falta de ar, convulsão, desmaio, dor no peito ou hemorragia?</strong> Não marque: vá já à urgência.
            </span>
          </p>
          <Link to="/urgencia" className={cx(botao, 'h-9 bg-white text-tinta hover:bg-fundo')}>
            Ver urgências
          </Link>
        </div>
      </div>

      {/* A Josefa */}
      <motion.section {...aparecer} className="mx-auto max-w-6xl px-5 py-12 lg:px-8 lg:py-16">
        <h2 className="max-w-xl text-[28px] leading-tight lg:text-4xl">A mesma manhã da Josefa, com uma ida ao médico em vez de duas</h2>
        <p className="mt-3 max-w-lg text-sm text-suave">Ela chega com febre e tem a consulta prevista para daqui a 36 minutos. O teste demora 20. Dá tempo.</p>
        <Linha titulo="Hoje" partes={[['Espera', 42, 'bg-fundo'], ['1.ª consulta', 14, 'bg-aco text-white'], ['Teste de malária', 18, 'bg-linha'], ['Espera', 14, 'bg-fundo'], ['2.ª', 8, 'bg-aco text-white']]} />
        <Linha titulo="Com o Kura" partes={[['Teste de malária', 22, 'bg-menta'], ['Espera', 19, 'bg-fundo'], ['Consulta', 14, 'bg-aco text-white']]} fim="40 minutos mais cedo" />
        <p className="mt-4 text-xs text-suave">Exemplo com tempos ilustrativos. Os valores reais serão medidos no piloto.</p>
      </motion.section>

      {/* Como funciona */}
      <section id="como" className="mx-auto max-w-6xl scroll-mt-6 px-5 pb-14 lg:px-8">
        <motion.h2 {...aparecer} className="text-[28px] lg:text-4xl">
          Como funciona
        </motion.h2>
        <div className="mt-6 grid gap-6 md:grid-cols-3">
          <Passo atraso={0} titulo="Marque sem sair de casa" texto="Escolha uma hora com menos gente. Quem chega sem marcação entra na mesma fila.">
            <Calendario dia={hoje.getDate()} mes={hoje.toLocaleDateString('pt-PT', { month: 'long' }).replace(/^./, (c) => c.toUpperCase())} legenda="Hoje" />
          </Passo>
          <Passo atraso={0.1} titulo="Adiante enquanto espera" texto="Se der tempo e o médico autorizar, faz o teste antes da consulta. Casos urgentes nunca esperam por isso.">
            <div className="flex items-center gap-6">
              <TesteRapido className="h-28 rotate-[-8deg]" />
              <Relogio className="w-28" />
            </div>
          </Passo>
          <Passo atraso={0.2} titulo="Entre já com o resultado" texto="O médico recebe os sinais vitais e o teste prontos, e decide numa só consulta.">
            <Bilhete senha="A099" hora="09:36" />
          </Passo>
        </div>
      </section>

      {/* Canais */}
      <section id="canais" className="scroll-mt-6 bg-seleccao">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-5 py-14 lg:grid-cols-[1.4fr_1fr] lg:px-8">
          <motion.div {...aparecer}>
            <h2 className="text-[28px] lg:text-4xl">Não precisa de smartphone</h2>
            <div className="mt-6 grid gap-6 sm:grid-cols-2">
              {[
                [Smartphone, 'USSD', 'Num telemóvel simples, sem internet.'],
                [MessageSquare, 'WhatsApp', 'A mesma conversa, por mensagens.'],
                [Globe, 'Web', 'Nesta página, em dois passos.'],
                [Accessibility, 'Balcão', 'Com BI, cédula ou sem documento.'],
              ].map(([Icone, t, d], i) => {
                const I = Icone as typeof Smartphone
                return (
                  <motion.div key={t as string} {...aparecer} transition={{ ...aparecer.transition, delay: i * 0.08 }}>
                    <I className="size-5" strokeWidth={1.6} />
                    <h3 className="mt-2 font-texto font-semibold">{t as string}</h3>
                    <p className="text-sm text-suave">{d as string}</p>
                  </motion.div>
                )
              })}
            </div>
          </motion.div>
          <div className="relative mx-auto h-64 w-64">
            <Flutuar className="absolute top-4 left-0 w-40 -rotate-6" atraso={0.5}>
              <Temperatura className="w-full" />
            </Flutuar>
            <Flutuar className="absolute right-2 bottom-0 w-32 rotate-6">
              <Telemovel className="w-full" />
            </Flutuar>
          </div>
        </div>
      </section>

      {/* Números e profissionais */}
      <section className="mx-auto grid max-w-6xl gap-10 px-5 py-14 lg:grid-cols-2 lg:px-8">
        <motion.div {...aparecer}>
          <div className="font-titulo text-7xl">83%</div>
          <p className="mt-2 max-w-md text-sm">dos profissionais ouvidos em duas unidades de saúde de Luanda disseram que os utentes são atendidos por ordem de chegada.</p>
          <p className="mt-2 text-xs text-suave">Mayuenge, Bastos e Santana, BMC Health Services Research, 2025. 120 profissionais.</p>
        </motion.div>
        <motion.div {...aparecer} transition={{ ...aparecer.transition, delay: 0.1 }}>
          <h2 className="text-2xl">Para unidades de saúde</h2>
          <p className="mt-2 max-w-md text-sm text-suave">
            Do posto ao hospital geral, o mesmo modelo: ordenar pela gravidade, prever a hora e adiantar o que der tempo. Continua a funcionar quando a internet falha.
          </p>
          <Link to="/entrar" className={cx(botao, 'mt-4 bg-tinta text-white hover:bg-aco')}>
            Entrar como profissional
          </Link>
        </motion.div>
      </section>

      <footer className="fundo-grelha text-white">
        <Padrao />
        <div className="mx-auto grid max-w-6xl gap-3 px-5 py-6 sm:grid-cols-2 lg:px-8">
          <span className="text-menta">
            <Logo altura={34} />
          </span>
          <p className="text-xs text-white/80">Protótipo para a Expo Jovem 2026. Os nomes, as senhas e as horas são fictícios. Esta página não substitui um profissional de saúde.</p>
        </div>
      </footer>

      <NavegacaoUtente />
    </div>
  )
}

function Linha({ titulo, partes, fim }: { titulo: string; partes: [string, number, string][]; fim?: string }) {
  return (
    <div className="mt-6">
      <h3 className="mb-2 font-texto text-sm font-semibold">{titulo}</h3>
      <div className="flex flex-col gap-1 sm:flex-row sm:items-stretch">
        {partes.map(([t, w, c], i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, scaleX: 0 }}
            whileInView={{ opacity: 1, scaleX: 1 }}
            viewport={{ once: true }}
            transition={{ duration: 0.45, delay: 0.15 + i * 0.18, ease: 'easeOut' }}
            style={{ flexBasis: `${w}%`, transformOrigin: 'left' }}
            className={cx('flex h-10 shrink-0 items-center justify-center px-2 text-xs whitespace-nowrap', c)}
          >
            {t}
          </motion.div>
        ))}
        {fim && (
          <motion.span initial={{ opacity: 0, x: -8 }} whileInView={{ opacity: 1, x: 0 }} viewport={{ once: true }} transition={{ delay: 0.8 }} className="flex items-center px-3 text-sm font-semibold">
            {fim}
          </motion.span>
        )}
      </div>
    </div>
  )
}

function Passo({ titulo, texto, children, atraso }: { titulo: string; texto: string; children: ReactNode; atraso: number }) {
  return (
    <motion.div {...aparecer} transition={{ ...aparecer.transition, delay: atraso }} whileHover={{ y: -4 }}>
      <div className="grid h-48 place-items-center rounded-[4px] bg-fundo">{children}</div>
      <h3 className="mt-3 font-texto font-semibold">{titulo}</h3>
      <p className="mt-1 text-sm text-suave">{texto}</p>
    </motion.div>
  )
}
