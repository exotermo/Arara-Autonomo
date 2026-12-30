import { AcoesPostagem } from './AcoesPostagem'
import type { PostagemProjeto } from '../api'
import { resumoMetricas, type Etapa } from '../etapas'
import { rotuloPostagem } from '../postagem'

export default function CartaoPostagemProjeto({ id, dados, erro, detalhes, repetir }: {
  id: string; dados: PostagemProjeto | null; erro: string | null; detalhes: Etapa[]; repetir: () => void
}) {
  return (
    <section className="bloco postagem-projeto" aria-labelledby="titulo-postagem">
      <header>
        <h2 id="titulo-postagem">Postagem</h2>
        <a className="botao primario" href={`#/projeto/${id}/editor?exportar=1`}>Abrir exportação e postagem</a>
      </header>
      {erro && <p className="erro" role="alert">{erro} <button className="botao" onClick={repetir}>Tentar de novo</button></p>}
      {!dados && !erro && <p role="status">Consultando redes…</p>}
      {dados && <>
        {detalhes.map(e => <p key={e.chave} className={`situacao ${e.estado}`}>
          {e.chave === 'desempenho' && <strong>Total · </strong>}{e.detalhe}
        </p>)}
        {!dados.destinos.length && <p className="nota">Nenhuma rede disponível.</p>}
        <ul>
          {dados.destinos.map(destino => {
            const { codigo, nome, estado, desempenho, correcaoPendente } = destino
            return (
              <li key={codigo}>
                <div><strong>{nome}</strong>
                  <span className="postagem-selo" data-estado={estado}>{rotuloPostagem(estado, correcaoPendente)}</span>
                </div>
                <AcoesPostagem projetoId={id} destino={destino} atualizar={repetir} />
                {desempenho && <p>{resumoMetricas(desempenho)} · {desempenho.compartilhamentos.toLocaleString('pt-BR')} {desempenho.compartilhamentos === 1 ? 'compartilhamento' : 'compartilhamentos'}</p>}
              </li>
            )
          })}
        </ul>
      </>}
    </section>
  )
}
