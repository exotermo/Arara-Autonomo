import { somAtivo, mudarSom } from '../som'
import { lazy, Suspense, useEffect, useState, type KeyboardEvent } from 'react'
import { api, NOME_FRENTE, type Usuario } from '../api'
import { Icone } from '../componentes/Icones'
import { aparenciaAtual, destaques, mudarAparencia, padrao, temas, type Aparencia } from '../tema'
import { formatarBytes } from '../uso'
import { parametros } from '../rota'

const Publicacao = lazy(() => import('./Publicacao'))

export function Configuracoes({ admin }: { admin: boolean }) {
  const abas = ['Pagamento', 'Aparência', 'Conta']
  if (admin) abas.push('Publicação')
  const inicial = admin && parametros(location.hash).get('aba') === 'publicacao' ? abas.indexOf('Publicação') : 0
  const [ativa, selecionar] = useState(inicial)
  useEffect(() => { selecionar(inicial) }, [inicial])

  function navegar(e: KeyboardEvent<HTMLButtonElement>) {
    const destinos: Record<string, number> = {
      ArrowRight: (ativa + 1) % abas.length, ArrowLeft: (ativa + abas.length - 1) % abas.length,
      Home: 0, End: abas.length - 1,
    }
    const indice = destinos[e.key]
    if (indice === undefined) return
    e.preventDefault()
    selecionar(indice)
    document.getElementById('aba-' + indice)?.focus()
  }

  return (
    <section className="config">
      <h1>Configurações</h1>
      <div role="tablist" aria-label="Configurações">
        {abas.map((nome, i) => (
          <button key={nome} role="tab" id={'aba-' + i} aria-controls={'painel-' + i}
            aria-selected={ativa === i} tabIndex={ativa === i ? 0 : -1}
            onClick={() => selecionar(i)} onKeyDown={navegar}>{nome}</button>
        ))}
      </div>
      {abas.map((nome, i) => (
        <div key={nome} role="tabpanel" id={'painel-' + i} aria-labelledby={'aba-' + i} hidden={ativa !== i} tabIndex={0}>
          {nome === 'Publicação' && ativa === i && <Suspense fallback={<p role="status">Carregando redes…</p>}>
            <Publicacao />
          </Suspense>}
          {i === 0 && <Pagamento />}
          {i === 1 && <Preferencias />}
          {i === 2 && <div className="cartao">
            <h2>Perfil e segurança</h2>
            <p>Confira seus dados e gerencie a segurança do acesso ao estúdio.</p>
            <a className="botao primario" href="#/conta">Minha conta <Icone nome="seta" /></a>
          </div>}
        </div>
      ))}
    </section>
  )
}

function Pagamento() {
  const [usuario, definir] = useState<Usuario | null>(null)
  const [erro, falhar] = useState(false)
  const [tentativa, repetir] = useState(0)

  // Atualiza o saldo ao voltar do Pix, mesmo que a sessão continue aberta.
  useEffect(() => {
    let ativo = true
    api.eu().then(u => { if (ativo) definir(u) }).catch(() => { if (ativo) falhar(true) })
    return () => { ativo = false }
  }, [tentativa])

  if (erro) return <div className="cartao">
    <p role="alert">Não foi possível consultar seu plano.</p>
    <button className="botao" onClick={() => { falhar(false); repetir(tentativa + 1) }}>Tentar novamente</button>
  </div>
  if (!usuario) return <p role="status" aria-busy="true">Consultando seu plano…</p>

  return <>
    <div className="cartao config-plano">
      <div>
        <h2>Plano atual</h2>
        {usuario.frentes.length ? <ul>{usuario.frentes.map(f => (
          <li key={f}><Icone nome="check" tamanho={18} />{NOME_FRENTE[f]}</li>
        ))}</ul> : <p>Nenhuma frente contratada.</p>}
        <p className="nota">Cota de armazenamento · {formatarBytes(usuario.quotaBytes)}</p>
      </div>
      <div className="config-saldo">
        <h2>Créditos de vídeo</h2>
        {usuario.creditosVideo == null ? <p>Saldo não informado.</p> :
          <strong>{usuario.creditosVideo.toLocaleString('pt-BR')}</strong>}
        <a className="botao primario" href="#/comprar">Comprar mais <Icone nome="seta" tamanho={17} /></a>
        <p className="nota">Pix pelo Mercado Pago</p>
      </div>
    </div>
    <div className="config-futuros">
      <div className="cartao">
        <span className="selo-status breve">Em breve</span>
        <h3>Histórico de pagamentos</h3>
        <p>Você poderá consultar suas compras anteriores por aqui.</p>
      </div>
      <div className="cartao">
        <span className="selo-status breve">Em breve</span>
        <h3>Forma de pagamento salva</h3>
        <p>Por enquanto, cada compra gera um novo Pix.</p>
      </div>
    </div>
  </>
}

function Preferencias() {
  const [sons, definirSons] = useState(somAtivo)
  const [valor, definir] = useState(aparenciaAtual)
  const [aviso, avisar] = useState('')
  function escolher(novo: Aparencia) {
    definir(novo)
    avisar(mudarAparencia(novo) ? 'Preferências salvas neste navegador.' : 'Alteração aplicada, mas o navegador bloqueou o armazenamento.')
  }
  return <div className="cartao">
    <fieldset>
      <legend>Tema</legend>
      <p className="nota">O modo automático acompanha o tema do seu dispositivo.</p>
      <div className="config-opcoes">
        {(Object.keys(temas) as Array<Aparencia['tema']>).map(tema => (
          <label key={tema}>
            <input type="radio" name="tema" checked={valor.tema === tema} onChange={() => escolher({ ...valor, tema })} />
            {temas[tema]}
          </label>
        ))}
      </div>
    </fieldset>
    <fieldset>
      <legend>Cor de destaque</legend>
      <div className="config-opcoes">
        {(Object.keys(destaques) as Array<Aparencia['destaque']>).map(destaque => (
          <label key={destaque} data-destaque={destaque}>
            <input type="radio" name="destaque" checked={valor.destaque === destaque} onChange={() => escolher({ ...valor, destaque })} />
            {destaques[destaque]}
          </label>
        ))}
      </div>
    </fieldset>
    <fieldset>
      <legend>Som da interface</legend>
      <div className="config-opcoes">
        <label>
          <input type="checkbox" checked={sons} onChange={e => {
            const ativo = e.target.checked
            definirSons(ativo)
            avisar(mudarSom(ativo) ? 'Preferências salvas neste navegador.' : 'Som alterado apenas nesta sessão.')
          }} />
          Som ao clicar
        </label>
      </div>
    </fieldset>
    <div className="config-previa">
      <span><Icone nome="check" /></span>
      <div><strong>Pré-visualização</strong><p>Veja como ficam as cores e o texto no painel.</p></div>
    </div>
    <button className="botao" onClick={() => { definirSons(true); mudarSom(true); escolher(padrao) }}>Restaurar padrão</button>
    <p role="status" className="nota">{aviso}</p>
  </div>
}
