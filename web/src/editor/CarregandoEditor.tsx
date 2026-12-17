import { Lottie } from '../componentes/Lottie'
import carregando from '../animacoes/carregando.json'

export function CarregandoEditor() {
  return <p className="ed-vazio" role="status"><Lottie src={carregando} loop className="ed-carga" />Carregando o editor…</p>
}
