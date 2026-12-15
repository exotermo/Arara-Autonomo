// Presets de animação (producao-audiovisual/presets/*.json). Os "pronto: true" precisam ter arquivo lá
// (testes/test_presets.py confere). Os outros chegam com a biblioteca de cenas do marco 057.
export interface PresetInfo { id: string; nome: string; desc: string; pronto: boolean; emoji: string; claude: string }

export const PRESETS: PresetInfo[] = [
  { id: 'padrao', nome: 'Episódio padrão', emoji: '🎬', pronto: true, claude: 'só se o teste reprovar',
    desc: 'Problema, tentativas desastradas, produto em uso em close e olhar para a câmera no fim' },
  { id: 'caos_total', nome: 'Caos total', emoji: '🌀', pronto: true, claude: 'só se o teste reprovar',
    desc: 'Reações exageradas, câmera tremendo e produto que sai da mão logo' },
  { id: 'demonstracao_calma', nome: 'Demonstração calma', emoji: '🎯', pronto: true, claude: 'só se o teste reprovar',
    desc: 'Poucas reações, câmera firme, produto mais tempo em close e final comemorando' },
  { id: 'claude_livre', nome: 'Cena sob medida (Claude)', emoji: '✨', pronto: true, claude: 'sempre',
    desc: 'O Claude escreve a cena do zero para o roteiro: mais personalizado, mais lento e mais caro' },
  { id: 'unboxing', nome: 'Unboxing maluco', emoji: '📦', pronto: false, claude: '—',
    desc: 'Caixa que reage, produto saindo em câmera lenta' },
  { id: 'antes-depois', nome: 'Antes e depois', emoji: '🧹', pronto: false, claude: '—',
    desc: 'Cenário bagunçado que se arruma em timelapse' },
]
