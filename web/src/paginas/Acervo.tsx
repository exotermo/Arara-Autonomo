import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { api, ErroApi, type Acervo as Dados, type Boneco, type Cenario, type Modelo } from '../api'
import { filtrarObjetos, formatoArquivo, intervaloAcervo, medidas, porCategoria, porMotor, textoLimites, validarEnvio, validarNome } from '../acervo'
import { motores, type Motor } from '../presets'
import { BibliotecaElenco, abasElenco, type AbaElenco } from './Elenco'
import { parametros, useSondagem } from '../rota'
import { Esqueleto } from '../componentes/Basicos'
import { Icone, type NomeIcone } from '../componentes/Icones'
import './acervo.css'

type Item = Boneco | Cenario | Modelo
const estados = { ANALISANDO: 'Analisando', PRONTO: 'Pronto', RECUSADO: 'Recusado' }

export function AbasPresets({ atual }: { atual: 'presets' | 'acervo' | AbaElenco }) {
  return <nav className="ac-abas" aria-label="Biblioteca de presets">
    <a href="#/presets" aria-current={atual === 'presets' ? 'page' : undefined}>Presets</a>
    <a href="#/presets/acervo" aria-current={atual === 'acervo' ? 'page' : undefined}>Acervo</a>
    {abasElenco.map(({ id, nome }) => <a key={id} href={'#/presets/acervo?aba=' + id}
      aria-current={atual === id ? 'page' : undefined}>{nome}</a>)}
  </nav>
}

function Miniatura({ url, icone }: { url: string | null; icone: NomeIcone }) {
  const [falha, setFalha] = useState<string>()
  return url && url !== falha
    ? <img className="ac-thumb" src={url} alt="" loading="lazy" onError={() => setFalha(url)} />
    : <span className="ac-thumb" aria-hidden="true"><Icone nome={icone} tamanho={34} /></span>
}

function icone(item: Item) {
  return 'variacoes' in item ? 'usuario' : 'id' in item ? 'presets' : 'inicio'
}

function Figurinos({ item }: { item: Boneco }) {
  return <>
    {!!item.variacoes.length && <div className="ac-roupas">{item.variacoes.map(v =>
      <div key={v.slug} title={v.descricao}><Miniatura url={v.thumb} icone="usuario" />{v.nome}</div>)}</div>}
    {item.cores && <>
      <div className="ac-cores">{Object.entries(item.cores).map(([nome, cor]) =>
        <span key={nome}><i style={{ backgroundColor: cor }} />{nome === 'calca' ? 'calça' : nome}</span>)}</div>
      <p className="nota">As cores mudam em cada preset (campo Personagem)</p>
    </>}
  </>
}

function Info({ item, dados, detalhe = false }: { item: Item; dados: Dados; detalhe?: boolean }) {
  return <>
    {'id' in item && <>
      <span className="nota">{dados.categorias.find(c => c.slug === item.categoria)?.nome ?? item.categoria}</span>
      {item.dims && <span className="nota">{medidas(item.dims)}</span>}
      {item.status && <span aria-live="polite" className="ac-status" data-status={item.status}>{estados[item.status]}</span>}
      {item.erro && <span className="erro">{item.erro}</span>}
    </>}
    {(detalhe || !('id' in item)) && <>
      <p className="nota ac-desc">{item.descricao}</p>
      <div className="ac-selos">{item.motores.map(m => <span key={m}>{motores[m]}</span>)}</div>
      {'planos' in item && item.tipo === '3d' && !!item.planos?.length && <p className="nota">Planos de câmera · {item.planos.join(', ')}</p>}
    </>}
    {'variacoes' in item && <Figurinos item={item} />}
  </>
}

async function carregar() {
  try { return await api.acervo() }
  catch (e) {
    if (e instanceof ErroApi && e.status === 404) return 'preparando' as const
    throw e
  }
}

export function Acervo({ admin }: { admin: boolean }) {
  const aba = abasElenco.find(a => a.id === parametros(location.hash).get('aba'))
  if (aba) return <>
    <AbasPresets atual={aba.id} />
    <BibliotecaElenco key={aba.id} aba={aba.id} admin={admin} />
  </>
  return <AcervoOriginal />
}

function AcervoOriginal() {
  const [rodada, atualizar] = useState(0)
  const { dados, erro } = useSondagem(carregar, d => intervaloAcervo(d === 'preparando' ? null : d), [rodada])
  const recarregar = () => atualizar(n => n + 1)
  return <>
    <AbasPresets atual="acervo" />
    <div className="pagina-topo"><div><h1>Acervo</h1>
      <p className="nota">Explore os personagens, cenários e objetos dos seus vídeos.</p></div></div>
    {erro && <div role="alert" className="erro">Não foi possível atualizar o acervo. <button className="botao" onClick={recarregar}>Tentar de novo</button></div>}
    {!dados && !erro && <Esqueleto />}
    {dados === 'preparando' ? <p className="cartao" role="status">O acervo ainda está sendo preparado.</p>
      : dados && <Catalogo dados={dados} recarregar={recarregar} />}
  </>
}

function Chip({ ativo, children, clicar }: { ativo: boolean; children: ReactNode; clicar: () => void }) {
  return <button className="chip" aria-pressed={ativo} onClick={clicar}>{children}</button>
}

function Catalogo({ dados, recarregar }: { dados: Dados; recarregar: () => void }) {
  const [motor, setMotor] = useState<Motor | ''>('')
  const [tipo, setTipo] = useState('')
  const [categoria, setCategoria] = useState('')
  const [busca, setBusca] = useState('')
  const [aberto, abrir] = useState<Item | 'envio' | null>(null)
  const [aviso, avisar] = useState('')
  const [erro, falha] = useState('')
  const meus = useRef<HTMLElement>(null)
  const { limites } = dados
  const bonecos = porMotor(dados.bonecos, motor)
  const cenarios = porMotor(dados.cenarios, motor).filter(c => !tipo || c.tipo === tipo)
  const encontrados = filtrarObjetos(dados.modelos, motor, '', busca)
  const objetos = porCategoria(encontrados, categoria)
  const proprios = dados.modelos.filter(m => m.origem === 'meu')
  const visiveis = porMotor(proprios, motor)
  const detalhe = aberto && aberto !== 'envio' && 'id' in aberto
    ? dados.modelos.find(m => m.id === aberto.id) : aberto

  function concluir(mensagem: string) {
    abrir(null)
    falha('')
    avisar(mensagem)
    recarregar()
  }

  async function apagar(m: Modelo) {
    if (!confirm('Apagar “' + m.nome + '” do acervo?')) return
    await api.apagarModelo(m.id)
    concluir('Modelo apagado.')
  }

  function grade(itens: Item[], vazio = 'Nenhum resultado para estes filtros.') {
    if (!itens.length) return <p className="nota">{vazio}</p>
    return <div className="ac-grade">{itens.map(item =>
      <article className="ac-card" key={'id' in item ? item.id : item.slug}>
        <Miniatura url={item.thumb} icone={icone(item)} />
        <div className="ac-info">
          <h3><button onClick={() => abrir(item)}>{item.nome}</button></h3>
          <Info item={item} dados={dados} />
          {'id' in item && item.origem === 'meu' && item.status === 'RECUSADO' &&
            <button className="botao ac-apagar" onClick={() => apagar(item).catch(e => falha(e.message))}>Apagar</button>}
        </div>
      </article>)}</div>
  }

  return <div className="ac-catalogo">
    <div className="chips" role="group" aria-label="Motor">
      <Chip ativo={!motor} clicar={() => setMotor('')}>Todos os motores</Chip>
      {(Object.keys(motores) as Motor[]).map(m => <Chip key={m} ativo={motor === m} clicar={() => setMotor(m)}>{motores[m]}</Chip>)}
    </div>
    <section className="ac-bonecos"><h2>Bonecos <span>{bonecos.length}</span></h2>{grade(bonecos)}</section>
    <section className="ac-cenarios">
      <div className="ac-linha"><h2>Cenários <span>{cenarios.length}</span></h2>
        <div className="chips" role="group" aria-label="Tipo de cenário">
          {['3d', '2d', ''].map(t => <Chip key={t} ativo={tipo === t} clicar={() => setTipo(t)}>{t.toUpperCase() || 'Todos'}</Chip>)}
        </div>
      </div>
      {grade(cenarios)}
    </section>
    <section>
      <div className="ac-linha"><h2>Objetos 3D <span>{objetos.length}</span></h2>
        <input type="search" placeholder="Buscar por nome ou descrição" aria-label="Buscar objetos por nome ou descrição"
          value={busca} onChange={e => setBusca(e.target.value)} /></div>
      <div className="chips" role="group" aria-label="Categoria">
        <Chip ativo={!categoria} clicar={() => setCategoria('')}>Todas <em>{encontrados.length}</em></Chip>
        {dados.categorias.map(c => <Chip key={c.slug} ativo={categoria === c.slug} clicar={() => setCategoria(c.slug)}>
          {c.nome} <em>{porCategoria(encontrados, c.slug).length}</em></Chip>)}
      </div>
      {grade(objetos)}
    </section>
    <section ref={meus}>
      <div className="ac-linha"><h2>Meus modelos <span>{limites.usados}/{limites.maxModelos}</span></h2>
        <button className="botao primario" onClick={() => abrir('envio')} disabled={limites.usados >= limites.maxModelos}>Enviar modelo</button></div>
      {limites.usados >= limites.maxModelos && <p className="nota">Limite atingido. Apague um modelo para enviar outro.</p>}
      <div role="status">{aviso}</div>
      {erro && <p className="erro" role="alert">{erro}</p>}
      {grade(visiveis, proprios.length ? 'Nenhum modelo para este motor.' : 'Envie um objeto seu (.glb) ou um recorte 2D (.png/.svg) para usar nos vídeos.')}
    </section>
    {detalhe && <Painel item={detalhe} dados={dados} fechar={() => abrir(null)} apagar={apagar}
      salvar={() => {
        if (detalhe === 'envio') {
          setMotor('')
          requestAnimationFrame(() => meus.current?.scrollIntoView({ block: 'start' }))
        }
        concluir(detalhe === 'envio' ? 'Modelo enviado para análise.' : 'Modelo atualizado.')
      }} />}
  </div>
}

interface PropsPainel {
  item: Item | 'envio'
  dados: Dados
  fechar: () => void
  salvar: () => void
  apagar: (m: Modelo) => Promise<void>
}

function Painel({ item, dados, fechar, salvar, apagar }: PropsPainel) {
  const dialogo = useRef<HTMLDialogElement>(null)
  const modelo = item !== 'envio' && 'id' in item && item.origem === 'meu' ? item : null
  const [nome, setNome] = useState(modelo?.nome ?? '')
  const [categoria, setCategoria] = useState(modelo?.categoria ?? dados.categorias[0]?.slug ?? '')
  const [arquivo, setArquivo] = useState<File | null>(null)
  const [direitos, setDireitos] = useState(false)
  const [progresso, setProgresso] = useState(0)
  const [ocupado, setOcupado] = useState(false)
  const [erro, setErro] = useState('')
  const [copia, setCopia] = useState('')

  useLayoutEffect(() => {
    const el = dialogo.current!
    el.showModal()
    return () => el.close()
  }, [])

  async function executar(acao: () => Promise<void>) {
    setOcupado(true)
    setErro('')
    try { await acao() }
    catch (e) { setErro((e as Error).message) }
    finally { setOcupado(false) }
  }

  function gravar() {
    const aviso = modelo ? validarNome(nome) : validarEnvio(arquivo, nome, direitos, dados.limites)
    if (aviso || !categoria) return setErro(aviso || 'Escolha uma categoria.')
    const campos = { nome: nome.trim(), categoria }
    executar(async () => {
      if (modelo) await api.editarModelo(modelo.id, campos)
      else if (arquivo) {
        setProgresso(0)
        await api.enviarModelo(arquivo, campos, setProgresso)
      }
      salvar()
    })
  }

  async function copiar(slug: string) {
    try {
      await navigator.clipboard.writeText('@' + slug)
      setCopia('Copiado. Cole nas instruções de um preset sob medida.')
    } catch { setCopia('Copie a referência manualmente: @' + slug) }
  }

  return <dialog ref={dialogo} className="ac-painel" data-envio={item === 'envio'} aria-labelledby="ac-titulo"
    onCancel={e => { e.preventDefault(); if (!ocupado) fechar() }}
    onClick={e => { if (e.target === e.currentTarget && !ocupado) fechar() }}
    onKeyDown={e => {
      if (e.key !== 'Tab') return
      const campos = e.currentTarget.querySelectorAll<HTMLElement>(':enabled:is(button,input,select)')
      const primeiro = campos[0], ultimo = campos[campos.length - 1]
      if (primeiro && e.target === (e.shiftKey ? primeiro : ultimo)) {
        e.preventDefault()
        ;(e.shiftKey ? ultimo : primeiro).focus()
      }
    }}>
    <div className="ac-conteudo">
      <div className="ac-linha">
        <h2 id="ac-titulo">{item === 'envio' ? 'Enviar modelo' : item.nome}</h2>
        <button className="botao" disabled={ocupado} onClick={fechar}>Fechar</button>
      </div>
      {item !== 'envio' && <>
        <Miniatura url={item.thumb} icone={icone(item)} />
        <strong>{modelo ? 'Meu modelo' : 'Do Arara'} · {item.tipo.toUpperCase()}</strong>
        <Info item={item} dados={dados} detalhe />
        <div className="ac-linha"><code>@{item.slug}</code>
          <button className="botao" onClick={() => copiar(item.slug)}>Copiar referência</button></div>
        <div role="status">{copia}</div>
      </>}
      {(item === 'envio' || modelo) && <form noValidate onSubmit={e => { e.preventDefault(); gravar() }}>
        <fieldset disabled={ocupado}>
          {item === 'envio' && <>
            <p className="nota">{textoLimites(dados.limites)}</p>
            <label>Arquivo {arquivo && formatoArquivo(arquivo.name)?.tipo}
              <input required type="file" accept=".glb,.png,.svg" onChange={e => setArquivo(e.target.files?.[0] ?? null)} /></label>
          </>}
          <label>Nome<input required minLength={2} maxLength={60} value={nome} onChange={e => setNome(e.target.value)} /></label>
          <label>Categoria<select required value={categoria} onChange={e => setCategoria(e.target.value)}>
            {dados.categorias.map(c => <option key={c.slug} value={c.slug}>{c.nome}</option>)}
          </select></label>
          {item === 'envio' && <>
            <label className="ac-direitos"><input required type="checkbox" checked={direitos} onChange={e => setDireitos(e.target.checked)} />
              Tenho os direitos de uso deste arquivo</label>
            {ocupado && <progress max={100} value={progresso} aria-label="Progresso do envio" />}
          </>}
          {erro && <p className="erro" role="alert">{erro}</p>}
          <div className="ac-linha">
            <button className="botao primario">{modelo ? 'Salvar alterações' : 'Enviar'}</button>
            {modelo && <button type="button" className="botao perigo" onClick={() => executar(() => apagar(modelo))}>Apagar</button>}
          </div>
        </fieldset>
      </form>}
    </div>
  </dialog>
}
