import { Dialogo } from '../componentes/DialogoElenco'
import { useState } from 'react'
import { api } from '../api'
import { Esqueleto, Vazio } from '../componentes/Basicos'
import { intervaloElenco, etapaAtual, nomeDaVoz, progressoEtapas, type Ator, type Elenco } from '../elenco'
import { useSondagem } from '../rota'
import { NovoAtor } from './NovoAtor'
import { Visual } from './VisualAtor'
import './elenco.css'

export const abasElenco = [
  { id: 'atores', nome: 'Atores' }, { id: 'vozes', nome: 'Vozes' }, { id: 'cenarios', nome: 'Cenários' },
] as const
export type AbaElenco = typeof abasElenco[number]['id']
const acoes = { atores: 'Novo ator', vozes: 'Pedir uma voz', cenarios: 'Pedir um cenário' }

export function useElenco(acompanharVisuais = false) {
  const [rodada, atualizar] = useState(0)
  return { ...useSondagem(api.elenco, acompanharVisuais ? intervaloElenco : 60000, [rodada, acompanharVisuais]), recarregar: () => atualizar(n => n + 1) }
}

export function Falha({ erro, repetir }: { erro: string; repetir: () => void }) {
  return <div className="el-linha erro" role="alert">{erro}
    <button type="button" className="botao" onClick={repetir}>Tentar de novo</button>
  </div>
}

export function ResumoElenco() {
  const { dados, erro, recarregar } = useElenco()
  return <aside className="el-resumo el-linha">
    <strong>Elenco, vozes e cenários</strong>
    {erro ? <Falha erro={erro} repetir={recarregar} /> : !dados ? <span role="status">Carregando elenco…</span>
      : abasElenco.map(({ id, nome }) => <a key={id} href={'#/presets/acervo?aba=' + id}>
        {nome} ({dados[id === 'vozes' ? 'dubladores' : id].length})
      </a>)}
  </aside>
}

export function BibliotecaElenco({ aba, admin }: { aba: AbaElenco; admin: boolean }) {
  const { dados, erro, recarregar } = useElenco(aba === 'atores')
  const [aberto, abrir] = useState(false)
  const [aviso, avisar] = useState('')
  function sucesso(texto: string) {
    abrir(false)
    avisar(texto)
    recarregar()
  }
  const itens = dados?.[aba === 'vozes' ? 'dubladores' : aba]
  return <section className="elenco">
    <header className="pagina-topo">
      <div><p className="sobretitulo">Acervo</p><h1>{abasElenco.find(a => a.id === aba)?.nome}</h1></div>
      {dados && <button className="botao primario" onClick={() => { avisar(''); abrir(true) }}>{acoes[aba]}</button>}
    </header>
    {erro && <Falha erro={erro} repetir={recarregar} />}
    {!dados && !erro && <Esqueleto n={3} />}
    {aviso && <p role="status">{aviso}</p>}
    {itens?.length === 0 && <Vazio icone="usuario" titulo="Seu acervo ainda está vazio"
      texto={{ atores: 'Crie o primeiro ator para seus roteiros.', vozes: 'Peça uma voz para o seu elenco.', cenarios: 'Peça um cenário sob medida.' }[aba]} />}
    {dados && <div className="el-grade">
      {aba === 'atores' ? dados.atores.map(ator => <CartaoAtor key={ator.id} ator={ator} dados={dados} admin={admin} sucesso={sucesso} recarregar={recarregar} />)
        : itens?.map(item => <article className="cartao" key={item.id}>
          <h3>{item.nome}</h3>
          <div className="el-linha">
            {'motor' in item && <span className="selo cliente">{item.motor === 'kokoro' ? 'Kokoro' : 'Clone'}</span>}
            {item.status === 'EM_CRIACAO' && <span className="selo amarelo">{aba === 'vozes' ? 'em criação' : 'em montagem'}</span>}
          </div>
          {item.descricao && <p>{item.descricao}</p>}
        </article>)}
    </div>}
    {aberto && dados && (aba === 'atores'
      ? <NovoAtor dados={dados} fechar={() => abrir(false)} concluir={() => sucesso('Ator criado.')} />
      : <Pedido aba={aba} fechar={() => abrir(false)} concluir={() => sucesso('Pedido enviado.')} />)}
  </section>
}

function CartaoAtor({ ator, dados, admin, sucesso, recarregar }: {
  ator: Ator; dados: Elenco; admin: boolean; recarregar: () => void; sucesso: (mensagem: string) => void
}) {
  const [excluindo, excluir] = useState(false)
  const [ocupado, ocupar] = useState(false)
  const [erro, falhar] = useState('')
  const atual = etapaAtual(ator)
  const { feitas, total } = progressoEtapas(ator)
  async function executar(codigo?: string) {
    ocupar(true)
    falhar('')
    try {
      if (codigo) await api.concluirEtapa(ator.id, codigo)
      else await api.excluirAtor(ator.id)
      excluir(false)
      sucesso(codigo ? 'Etapa concluída.' : 'Ator excluído.')
    } catch (e) { falhar((e as Error).message) }
    finally { ocupar(false) }
  }
  return <article className="cartao">
    <div className="el-linha"><h3>{ator.nome}</h3><span className="selo cliente">{ator.tipo}</span>
      {ator.status === 'PRONTO' ? <span className="selo el-pronto">Pronto</span> : <span className="selo amarelo">Em criação</span>}
    </div>
    <p>Voz · {nomeDaVoz(ator.voz, dados.dubladores)}</p>
    {ator.tipo === '2.5D' && ator.visual &&
      <Visual ator={ator} visual={ator.visual} recarregar={recarregar} />}
    {ator.status === 'EM_CRIACAO' && total > 0 && <>
      <strong>{feitas} de {total} etapas feitas</strong>
      <ol className="el-etapas">{ator.etapas.map(e => <li key={e.codigo} aria-current={e === atual ? 'step' : undefined}>
        <span>{e.feita ? '✓ Feita' : e === atual ? 'Atual' : 'Pendente'}</span>
        <div>{e.rotulo} · {e.quem}
          {admin && e.quem === 'Arara' && !e.feita &&
            !(ator.tipo === '2.5D' && ['ARTE', 'PROFUNDIDADE', 'APROVACAO'].includes(e.codigo)) &&
            <button className="botao" disabled={ocupado} onClick={() => executar(e.codigo)}>Marcar como feita</button>}
        </div>
      </li>)}</ol>
    </>}
    {(ator.descricao || ator.aparencia || ator.personalidade) && <details>
      <summary>Detalhes</summary>
      {ator.descricao && <p><b>Descrição</b> · {ator.descricao}</p>}
      {ator.aparencia && <p><b>Aparência</b> · {ator.aparencia}</p>}
      {ator.personalidade && <p><b>Personalidade</b> · {ator.personalidade}</p>}
    </details>}
    {erro && !excluindo && <p role="alert" className="erro">{erro}</p>}
    {!ator.sistema && <button className="botao" disabled={ocupado} onClick={() => { falhar(''); excluir(true) }}>Excluir</button>}
    {excluindo && <Dialogo titulo={'Excluir ' + ator.nome + '?'} ocupado={ocupado} fechar={() => { excluir(false); falhar('') }}>
      <p>O ator será removido do seu acervo.</p>
      {erro && <p className="erro" role="alert">{erro}</p>}
      <div className="acoes"><button className="botao primario" disabled={ocupado} onClick={() => executar()}>Confirmar exclusão</button></div>
    </Dialogo>}
  </article>
}

function Pedido({ aba, fechar, concluir }: { aba: 'vozes' | 'cenarios'; fechar: () => void; concluir: () => void }) {
  const [nome, mudar] = useState('')
  const [descricao, descrever] = useState('')
  const [ocupado, ocupar] = useState(false)
  const [erro, falhar] = useState('')
  async function enviar() {
    ocupar(true)
    falhar('')
    try {
      const pedir = aba === 'vozes' ? api.pedirVoz : api.pedirCenario
      await pedir({ nome: nome.trim(), descricao: descricao.trim() || undefined })
      concluir()
    } catch (e) { falhar((e as Error).message) }
    finally { ocupar(false) }
  }
  return <Dialogo titulo={acoes[aba]} fechar={fechar} ocupado={ocupado}>
    <form onSubmit={e => { e.preventDefault(); enviar() }}>
      <p>{aba === 'vozes' ? 'A voz é criada a partir de uma amostra. Só use uma amostra com autorização de quem fala.' : 'Descreva o cenário que você quer montar sob medida.'}</p>
      <label>Nome<input value={nome} required onChange={e => mudar(e.target.value)} /></label>
      <label>Descrição (opcional)<textarea rows={4} value={descricao} onChange={e => descrever(e.target.value)} /></label>
      {erro && <p className="erro" role="alert">{erro}</p>}
      <button className="botao primario" disabled={ocupado || !nome.trim()}>{ocupado ? 'Enviando…' : 'Enviar pedido'}</button>
    </form>
  </Dialogo>
}
