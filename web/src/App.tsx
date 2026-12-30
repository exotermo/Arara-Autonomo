import { lazy, Suspense, useCallback, useEffect, useState, type ReactNode } from 'react'
import { api, EVENTO_SEM_SESSAO, NOME_FRENTE, type Frente, type DetalheProjeto, type Usuario } from './api'
import { Esqueleto, Vazio } from './componentes/Basicos'
import { frenteDa, useRota, type Rota } from './rota'
import { Inicio } from './paginas/Inicio'
import { Estudio } from './paginas/Estudio'
import { NovoVideo } from './paginas/NovoVideo'
import { EditorPagina } from './editor/EditorPagina'
import { Projeto } from './paginas/Projeto'
import { Link } from './paginas/Link'
import { EditorPreset } from './paginas/EditorPreset'
import { Acervo } from './paginas/Acervo'
import { Presets } from './paginas/Presets'
import { Integracoes } from './paginas/Integracoes'
import { Conta } from './paginas/Conta'
import { VideosTikTok } from './paginas/VideosTikTok'
import { Arquivos } from './paginas/Arquivos'
import { Login } from './paginas/Login'
import { Convite } from './paginas/Convite'
import { Comprar } from './paginas/Comprar'
import { Recibo } from './paginas/Recibo'
import { Termos } from './paginas/Termos'
import { Demo } from './paginas/Demo'
import { Previa } from './paginas/Previa'
import { Icone, type NomeIcone } from './componentes/Icones'
import { Configuracoes } from './paginas/Configuracoes'
import { Lateral } from './componentes/Lateral'

const Radar = lazy(() => import('./paginas/Radar'))

const NAV: { href: string; rotulo: string; icone: NomeIcone; ativa: (r: Rota) => boolean; frente?: string; grupo: string; contrato?: Frente }[] = [
  { href: '#/', rotulo: 'Início', icone: 'inicio', ativa: (r) => r.pagina === 'inicio', grupo: '' },
  { href: '#/estudio', rotulo: 'Vídeos 2D e 3D', icone: 'roteiro', frente: 'roteiro', grupo: 'Frentes', contrato: 'VIDEO3D',
    ativa: (r) => ['estudio', 'novo', 'projeto'].includes(r.pagina) },
  { href: '#/link', rotulo: 'Links e postagens', icone: 'link', frente: 'link', grupo: 'Frentes', contrato: 'LINK', ativa: (r) => r.pagina === 'link' },
  { href: '#/radar', rotulo: 'Radar de produtos', icone: 'radar', frente: 'radar', grupo: 'Frentes', contrato: 'RADAR', ativa: (r) => r.pagina === 'radar' },
  { href: '#/presets', rotulo: 'Presets', icone: 'presets', grupo: 'Biblioteca', ativa: (r) => ['presets', 'preset', 'acervo'].includes(r.pagina) },
  { href: '#/arquivos', rotulo: 'Arquivos', icone: 'pasta', grupo: 'Biblioteca', ativa: (r) => r.pagina === 'arquivos' || r.pagina === 'tiktok' },
  { href: '#/integracoes', rotulo: 'Integrações', icone: 'conta', grupo: 'Biblioteca', ativa: (r) => r.pagina === 'integracoes' },
  { href: '#/configuracoes', rotulo: 'Configurações', icone: 'engrenagem', grupo: 'Biblioteca', ativa: (r) => r.pagina === 'configuracoes' },
  { href: '#/conta', rotulo: 'Minha conta', icone: 'usuario', grupo: 'Biblioteca', ativa: (r) => r.pagina === 'conta' },
]

function Contratada({ u, f, children }: { u: Usuario; f: Frente; children: ReactNode }) {
  if (u.frentes.includes(f)) return <>{children}</>
  return <section><Vazio icone="usuario" titulo={`Sua conta não inclui “${NOME_FRENTE[f]}”`} texto="Essa frente não está contratada para o seu acesso. Peça ao administrador para liberar." /></section>
}

type Sessao = { fase: 'carregando' } | { fase: 'anonimo' } | { fase: 'logado'; usuario: Usuario }

function useSessao() {
  const [sessao, setSessao] = useState<Sessao>({ fase: 'carregando' })
  const recarregar = useCallback(() => {
    api.eu().then((usuario) => setSessao({ fase: 'logado', usuario })).catch(() => setSessao({ fase: 'anonimo' }))
  }, [])
  useEffect(() => {
    recarregar()
    const cai = () => setSessao({ fase: 'anonimo' })
    addEventListener(EVENTO_SEM_SESSAO, cai)
    return () => removeEventListener(EVENTO_SEM_SESSAO, cai)
  }, [recarregar])
  return { sessao, recarregar }
}

export function App() {
  const rota = useRota()
  const { sessao, recarregar } = useSessao()
  // Na volta, o navegador precisa medir o cartão antes de terminar a nova consulta.
  const [ultimo, lembrar] = useState<DetalheProjeto>()
  useEffect(() => {
    if (sessao.fase !== 'logado' || (rota.pagina !== 'editor' && rota.pagina !== 'projeto')) lembrar(undefined)
  }, [rota, sessao])
  if (rota.pagina === 'comprar') return <Comprar />
  if (rota.pagina === 'recibo') return <Recibo codigo={rota.codigo} />
  if (rota.pagina === 'termos') return <Termos />
  if (rota.pagina === 'demo') return <Demo />
  if (rota.pagina === 'previa') return <Previa token={rota.token} />
  if (rota.pagina === 'convite') return <Convite codigo={rota.codigo} aoConcluir={recarregar} />
  if (sessao.fase === 'carregando') return <main className="auth" aria-busy="true"><Esqueleto n={1} /></main>
  if (sessao.fase === 'anonimo') return <Login aoEntrar={recarregar} />
  const sair = () => api.sair().finally(() => { location.hash = '#/'; recarregar() })
  let grupo = '__'
  if (rota.pagina === 'editor') return (
    <main className="editor-palco"><EditorPagina admin={sessao.usuario.role === 'ADMIN'} key={rota.id} id={rota.id} lembrar={lembrar} /></main>
  )
  return (
    <div className="app" data-frente={frenteDa(rota)}>
      <a className="pular" href="#conteudo" onClick={(e) => { e.preventDefault(); document.getElementById('conteudo')?.focus() }}>Pular para o conteúdo</a>
      <Lateral pagina={rota.pagina}>
        {sessao.usuario.frentes.includes('VIDEO3D') && <a href="#/novo" className="botao primario novo" aria-label="Novo vídeo" title="Novo vídeo"><Icone nome="mais" /><span>Novo vídeo</span></a>}
        <nav id="nav-principal" aria-label="Principal">
          {NAV.map((n) => {
            const cabeca = n.grupo !== grupo ? (grupo = n.grupo, n.grupo) : null
            const bloqueada = n.contrato && !sessao.usuario.frentes.includes(n.contrato)
            const nome = bloqueada ? n.rotulo + ' não contratada' : n.rotulo
            return (
              <div key={n.href} className="nav-item-grupo">
                {cabeca && <p className="nav-grupo">{cabeca}</p>}
                <a href={n.href} aria-label={nome} title={nome} data-frente={n.frente} className={n.ativa(rota) ? 'ativo' : ''} aria-current={n.ativa(rota) ? 'page' : undefined}>
                  <span className="nav-ico"><Icone nome={n.icone} /></span><span className="nav-rotulo">{n.rotulo}</span>{' '}
                  {bloqueada && <small className="nav-trava">não contratada</small>}
                </a>
              </div>
            )
          })}
        </nav>
        <div className="lateral-usuario">
          <a href="#/conta" className="usuario-chip" aria-label={`${sessao.usuario.nome} ${sessao.usuario.role === 'ADMIN' ? 'Administrador' : 'Usuário'} · Minha conta`} title={sessao.usuario.nome}><span className="avatar" aria-hidden="true" data-inicial={sessao.usuario.nome.slice(0, 1).toUpperCase()} />
            <span><strong>{sessao.usuario.nome}</strong> <small>{sessao.usuario.role === 'ADMIN' ? 'Administrador' : 'Usuário'}</small></span></a>
          <button className="botao pequeno" aria-label="Sair" title="Sair" onClick={sair}><Icone nome="sair" /><span>Sair</span></button>
        </div>
      </Lateral>
      <main key={rota.pagina === 'projeto' ? rota.id : rota.pagina} id="conteudo" tabIndex={-1}>
        {rota.pagina === 'inicio' && <Inicio usuario={sessao.usuario} />}
        {rota.pagina === 'estudio' && <Contratada u={sessao.usuario} f="VIDEO3D"><Estudio /></Contratada>}
        {rota.pagina === 'novo' && <Contratada u={sessao.usuario} f="VIDEO3D"><NovoVideo key={location.hash} aoCriar={recarregar} /></Contratada>}
        {rota.pagina === 'projeto' && <Projeto id={rota.id} anterior={ultimo?.id === rota.id ? ultimo : undefined} lembrar={lembrar} />}
        {rota.pagina === 'link' && <Contratada u={sessao.usuario} f="LINK"><Link usuario={sessao.usuario.id} /></Contratada>}
        {rota.pagina === 'radar' && <Suspense fallback={<Esqueleto />}><Radar usuario={sessao.usuario} /></Suspense>}
        {rota.pagina === 'acervo' && <Acervo admin={sessao.usuario.role === 'ADMIN'} />}
        {rota.pagina === 'presets' && <Presets />}
        {rota.pagina === 'preset' && <EditorPreset key={rota.id} id={rota.id} />}
        {rota.pagina === 'arquivos' && <Arquivos />}
        {rota.pagina === 'tiktok' && <VideosTikTok />}
        {rota.pagina === 'integracoes' && <Integracoes radar={sessao.usuario.frentes.includes('RADAR')} />}
        {rota.pagina === 'configuracoes' && <Configuracoes admin={sessao.usuario.role === 'ADMIN'} />}
        {(rota.pagina === 'conta' || rota.pagina === 'entrar') && <Conta usuario={sessao.usuario} aoSair={sair} />}
      </main>
    </div>
  )
}
