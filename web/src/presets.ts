// Presets de animação (producao-audiovisual/presets/*.json). Os "pronto: true" precisam ter arquivo lá
// (testes/test_presets.py confere). Os outros chegam com a biblioteca de cenas do marco 057.
export interface PresetInfo {
  id: string
  nome: string
  desc: string
  pronto: boolean
  emoji: string
  claude: string
  estilo: '3D' | '2D'
  exemplo?: string
  poster?: string
  tags?: string[]
}

function previa(id: string) {
  return { exemplo: `/presets/${id}.mp4`, poster: `/presets/${id}.jpg` }
}

export const PRESETS: PresetInfo[] = [
  { id: 'padrao', nome: 'Episódio padrão', emoji: '🎬', pronto: true, claude: 'só se o teste reprovar',
    estilo: '3D', tags: ['humor', 'close'], ...previa('padrao'),
    desc: 'Problema, tentativas desastradas, produto em uso em close e olhar para a câmera no fim' },
  { id: 'caos_total', nome: 'Caos total', emoji: '🌀', pronto: true, claude: 'só se o teste reprovar',
    estilo: '3D', tags: ['rápido', 'exagerado'], ...previa('caos_total'),
    desc: 'Reações exageradas, câmera tremendo e produto que sai da mão logo' },
  { id: 'demonstracao_calma', nome: 'Demonstração calma', emoji: '🎯', pronto: true, claude: 'só se o teste reprovar',
    estilo: '3D', tags: ['calmo', 'detalhes'], ...previa('demonstracao_calma'),
    desc: 'Poucas reações, câmera firme, produto mais tempo em close e final comemorando' },
  { id: 'claude_livre', nome: 'Cena sob medida (Claude)', emoji: '✨', pronto: true, claude: 'sempre',
    estilo: '3D', tags: ['personalizado'], ...previa('claude_livre'),
    desc: 'Ações, enquadramentos e reações pensados para o seu roteiro. A produção leva mais tempo.' },
  { id: 'recorte_2d', nome: 'Recorte 2D', emoji: '✂️', pronto: false, claude: '—',
    estilo: '2D', tags: ['rápido', 'desenho'], ...previa('recorte_2d'),
    desc: 'Visual chapado com contorno, estilo desenho recortado. Renderiza bem mais rápido que o 3D.' },
  { id: 'unboxing', nome: 'Unboxing maluco', emoji: '📦', pronto: false, claude: '—',
    estilo: '3D', tags: ['surpresa', 'câmera lenta'],
    desc: 'Caixa que reage, produto saindo em câmera lenta' },
  { id: 'antes-depois', nome: 'Antes e depois', emoji: '🧹', pronto: false, claude: '—',
    estilo: '3D', tags: ['transformação'],
    desc: 'Cenário bagunçado que se arruma em timelapse' },
]
