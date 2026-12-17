// Ícones próprios em SVG (traço 1.8, 24×24); sem dependência externa.
const CAMINHOS = {
  menu: 'M3 5h18M3 12h18M3 19h18',
  sair: 'M10 4H4v16h6m-1-8h12m-5-5 5 5-5 5',
  engrenagem: 'M10 2h4l.6 2.7 2.2 1.2 2.6-.8 2 3.5-2 1.9v3l2 1.9-2 3.5-2.6-.8-2.2 1.2L14 22h-4l-.6-2.7-2.2-1.2-2.6.8-2-3.5 2-1.9v-3l-2-1.9 2-3.5 2.6.8 2.2-1.2ZM15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0',
  inicio: 'M3 11.5 12 4l9 7.5M5.5 10v9.5h13V10',
  roteiro: 'M4 7h16v12H4zM4 7l2.5-3.5h3L7 7m3.5 0 2.5-3.5h3L13.5 7m3.5 0 2.5-3.5',
  link: 'M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3A4 4 0 0 0 11 18.7l1-1',
  radar: 'M12 3v2m0 14v2M3 12h2m14 0h2M12 12l5-5M12 7.5a4.5 4.5 0 1 0 4.5 4.5M12 3a9 9 0 1 0 9 9',
  presets: 'M12 3 3 8l9 5 9-5zM3 12.5l9 5 9-5M3 16.5l9 5 9-5',
  conta: 'M9 7V3m6 4V3M7 7h10v4a5 5 0 0 1-10 0zM12 16v5',
  mais: 'M12 5v14M5 12h14',
  usuario: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8M4 20a8 8 0 0 1 16 0',
  pasta: 'M3 7a2 2 0 0 1 2-2h4l2 2.5h8a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z',
  zap: 'M13 3 5 13.5h6L10 21l8-10.5h-6z',
  check: 'm5 12.5 4.5 4.5L19 7.5',
  relogio: 'M12 7v5l3 2M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0',
  alerta: 'M12 8v5m0 3.5v.01M10.3 4.3 2.7 17.5A2 2 0 0 0 4.4 20.5h15.2a2 2 0 0 0 1.7-3L13.7 4.3a2 2 0 0 0-3.4 0',
  seta: 'M5 12h14m-5-5 5 5-5 5',
  play: 'M8 5.5v13l11-6.5z',
  arquivo: 'M4 7h16v3H4zM5.5 10v9h13v-9M10 14h4',
  busca: 'M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14m9 3-4.5-4.5',
} as const

export type NomeIcone = keyof typeof CAMINHOS

export function Icone({ nome, tamanho = 20 }: { nome: NomeIcone; tamanho?: number }) {
  return (
    <svg width={tamanho} height={tamanho} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d={CAMINHOS[nome]} />
    </svg>
  )
}
