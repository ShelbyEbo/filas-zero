import { api } from '../../api/client'
import { Cabecalho } from '../../components/LayoutProfissional'
import { useCarregar } from '../../hooks/useFila'
import { useUnidade } from '../../lib/contextos'
import { GraficosOntem } from './Direccao'

export default function Ontem() {
  const { unidadeId, fila } = useUnidade()
  const painel = useCarregar(`painel:${unidadeId}`, () => api.painel(unidadeId))
  const ontem = fila ? new Date(new Date(fila.agora).getTime() - 86400000).toISOString() : undefined
  return (
    <>
      <Cabecalho titulo="Ontem" subtitulo={fila && ontem ? `${fila.unidade.nome}, ${new Date(ontem).toLocaleDateString('pt-PT', { weekday: 'long', day: 'numeric', month: 'long' })}` : undefined} />
      <p className="-mt-2 mb-4 max-w-2xl text-sm text-suave">
        Quando chegam os utentes e onde se perde mais tempo. As etapas a escuro são as duas mais longas: é por elas que se começa.
      </p>
      <GraficosOntem painel={painel} />
    </>
  )
}
