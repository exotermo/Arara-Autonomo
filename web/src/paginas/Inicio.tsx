import { useState } from 'react'
import { api, type Usuario, type Uso } from '../api'
import { posicao, proximaAcao, progressoGeral } from '../etapas'
import { Barra, quando } from '../componentes/Etapas'
import { Esqueleto } from '../componentes/Basicos'
import { Cartao } from '../componentes/Projetos'
import { useSondagem } from '../rota'
import { Icone } from '../componentes/Icones'
import { amostras, creditos } from '../editorPreset'
import { motores, previas } from '../presets'
import { BRL, USD, ROTULO_TIPO, custosDiarios, formatarBytes, mesAtual } from '../uso'
import { PainelDesempenho } from './Desempenho'
import { Afiliados } from './Afiliados'
import { BarraCota } from './Arquivos'
import './inicio.css'

export function Inicio({ usuario }: { usuario: Usuario }) {
  const [mes, escolher] = useState(mesAtual)
  const { dados: uso, erro: falha } = useSondagem(() => api.uso(mes), 60000, [mes])
  const { dados: catalogo, erro: erroPresets } = useSondagem(api.presets, 60000, [])
  const estilos = (catalogo?.items ?? []).filter(p => p.sistema && p.ativo !== false && amostras[p.motor] === p.slug)
  const saldo = catalogo ? catalogo.creditos : usuario.creditosVideo
  const { dados, erro } = useSondagem(api.projetos, 5000, [])
  const todos = dados ?? []
  const esperando = todos.filter((p) => proximaAcao(p) || posicao(p).estado === 'espera')
  const producao = todos.filter((p) => p.status === 'SCRIPT_APPROVED' && posicao(p).estado === 'atual')
  const prontos = todos.filter((p) => p.status === 'VIDEO_APPROVED')
  const ultimo = prontos.find((p) => p.hasPreview && p.packageId)

  return (
    <section className="central">
      <header className="cab-central">
        <div>
          <p className="sobretitulo">Arara · Estúdio com IA</p>
          <h1>Central de criação</h1>
        </div>
        <div className="acoes-central">
          {saldo != null && saldo >= 0 && <a href="#/conta" className="saldo-central"><Icone nome="zap" tamanho={17} />{creditos(saldo)}</a>}
          <a className="botao" href="#/presets/novo?gerar=1">Gerar preset</a>
          <a className="botao primario" href="#/novo"><Icone nome="mais" tamanho={17} />Novo vídeo</a>
        </div>
      </header>

      <div className="titulo-central">
        <h2>Criar em 2D, 2.5D ou 3D</h2>
        <a className="atalho" href="#/presets">Todos os presets <Icone nome="seta" tamanho={16} /></a>
      </div>
      {!catalogo && <p className="nota" role="status">{erroPresets ? 'Os estilos estão indisponíveis no momento.' : 'Carregando estilos…'}</p>}
      <div className="estilos-central">
        {estilos.map(p => {
          const insuficiente = saldo != null && saldo >= 0 && saldo < p.custo
          return <a key={p.id} data-motor={p.motor} href={insuficiente ? `#/presets?ver=${p.slug}` : `#/novo?preset=${p.slug}`}>
            {previas[p.slug] && <img src={previas[p.slug].poster} alt="" onError={e => { e.currentTarget.hidden = true }} />}
            <div><strong>{motores[p.motor]}</strong><small>{creditos(p.custo)}</small></div>
            <Icone nome="seta" tamanho={17} />
          </a>
        })}
      </div>
      <nav className="fila-central" aria-label="Resumo de produção">
        <a href="#/estudio"><Icone nome="roteiro" tamanho={18} />Meus projetos</a>
        <span><b>{dados ? esperando.length : '—'}</b> aguardando você</span>
        <span><b>{dados ? producao.length : '—'}</b> em produção</span>
        <span><b>{dados ? prontos.length : '—'}</b> {prontos.length === 1 ? 'aprovado' : 'aprovados'}</span>
      </nav>

      <div className="titulo-central">
        <h2>Visão geral</h2>
        <input aria-label="Mês de referência" type="month" value={mes} max={mesAtual()} onChange={e => {
          if (e.target.value && e.target.validity.valid) escolher(e.target.value)
        }} />
      </div>
      {falha && <p role="alert" className="erro">Não foi possível atualizar o consumo. {falha}</p>}
      {uso?.mes === mes ? <div className="indicadores">
        <Consumo uso={uso} />
        <article className="indicador armazenamento">
          <h3><Icone nome="pasta" /> Armazenamento</h3>
          <strong className="valor">{formatarBytes(uso.armazenamento.usadosBytes)}</strong>
          <span>{uso.armazenamento.arquivos} {uso.armazenamento.arquivos === 1 ? 'arquivo guardado agora' : 'arquivos guardados agora'}</span>
          <BarraCota usados={uso.armazenamento.usadosBytes} cota={uso.armazenamento.cotaBytes} />
          <a className="atalho" href="#/arquivos">Gerenciar arquivos <Icone nome="seta" tamanho={16} /></a>
        </article>
        <Afiliados key={usuario.id + mes} usuario={usuario.id} uso={uso} projetos={todos} />
      </div> : !falha && <Esqueleto n={3} />}

      <PainelDesempenho key={usuario.id} usuario={usuario.id} />

      <nav className="atalhos-central" aria-label="Ferramentas">
        <a href="#/radar"><Icone nome="radar" />Radar de produtos</a>
        <a href="#/link"><Icone nome="link" />Links e postagens</a>
        <a href="#/integracoes"><Icone nome="conta" />Integrações</a>
      </nav>

      {erro && <p className="erro">Não consegui ler a API: {erro}</p>}
      {!dados && !erro && <Esqueleto n={3} />}

      {esperando.length > 0 && (
        <>
          <h2>Precisa de você</h2>
          <div className="grade">{esperando.slice(0, 6).map((p) => <Cartao key={p.id} p={p} />)}</div>
          {esperando.length > 6 && <p className="mais"><a href="#/estudio">Ver todos os {esperando.length} →</a></p>}
        </>
      )}

      {producao.length > 0 && (
        <>
          <h2>Em produção agora</h2>
          <div className="bloco lista-producao">
            {producao.slice(0, 5).map((p) => (
              <a key={p.id} href={`#/projeto/${p.id}`} className="linha-producao">
                <span>{p.titulo || p.topic}</span>
                <span className="mono">{p.progressText ?? posicao(p).detalhe} · {quando(p.progressAt)}</span>
                <Barra pct={progressoGeral(p)} animada />
              </a>
            ))}
          </div>
        </>
      )}

      {ultimo && ultimo.packageId && (
        <>
          <h2>Último vídeo aprovado</h2>
          <a className="bloco destaque-video" href={`#/projeto/${ultimo.id}`}>
            <video src={api.previa(ultimo.packageId)} preload="metadata" muted playsInline controls />
            <div>
              <h3>{ultimo.titulo || ultimo.topic}</h3>
              {ultimo.apelido && <p className="apelido">“{ultimo.apelido}”</p>}
              <p className="nota">Aprovado no WhatsApp · {quando(ultimo.updatedAt)}</p>
            </div>
          </a>
        </>
      )}
    </section>
  )
}

function Consumo({ uso }: { uso: Uso }) {
  const dias = custosDiarios(uso)
  const pico = Math.max(0.0001, ...dias.map(d => d.valor))
  const segundos = uso.porTipo.find(t => t.kind === 'GPU')?.quantidade ?? 0
  const horas = (segundos / 3600).toLocaleString('pt-BR', { maximumFractionDigits: 1 })
  const videos = uso.porVideo.length
  return <article className="indicador consumo">
    <h3><Icone nome="zap" /> Consumo estimado</h3>
    <strong className="valor">{BRL(uso.totalBrl)}</strong>
    <span>{USD(uso.totalUsd)} · {videos}{videos === 50 && '+'} {videos === 1 ? 'vídeo' : 'vídeos'} · {horas} h de GPU</span>
    <div className="grafico-central" role="img" aria-label={`Custo diário em reais. ${uso.porDia.length} dias com uso no mês.`}>
      {dias.map(({ dia, valor }) => <i key={dia} title={`Dia ${dia.slice(-2)} · ${BRL(valor)}`}
        style={{ height: valor > 0 ? `${Math.max(8, 100 * valor / pico)}%` : '4px' }} data-uso={valor > 0} />)}
    </div>
    {uso.porTipo.length > 0 && <details className="tipos-central">
      <summary>Custo por tipo</summary>
      {uso.porTipo.map(t => <div key={t.kind} className="linha-valor">
        <span>{ROTULO_TIPO[t.kind] ?? t.kind}</span><b>{USD(t.custoUsd)}</b>
      </div>)}
    </details>}
    <a className="atalho" href={`#/conta?aba=uso&mes=${uso.mes}`}>Ver custos por vídeo <Icone nome="seta" tamanho={16} /></a>
  </article>
}
