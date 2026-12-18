const marcas: Record<string, [string, string]> = {
  GOOGLE: ['#ed2441', 'M7 7h26q6 0 6 7v12q0 7-6 7H7q-6 0-6-7V14q0-7 6-7ZM16 13v14l12-7Z'],
  TIKTOK: ['#00afa8', 'M21 3h6q1 8 10 9v6q-6 0-10-4v12a11 11 0 1 1-13-11v6a5 5 0 1 0 7 5Z'],
  META: ['#2981f6', 'M2 26C2 8 13 2 21 15C30 2 38 12 38 26C38 37 29 37 23 28L19 22C9 41 2 35 2 26ZM7 26C7 33 12 27 17 18C12 10 7 18 7 26ZM23 18C30 30 34 34 33 25C32 15 28 11 23 18Z'],
  KWAI: ['#f57915', 'M5 10a7 7 0 1 1 14 0a7 7 0 1 1-14 0Zm4 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0Zm12 0a7 7 0 1 1 14 0a7 7 0 1 1-14 0Zm4 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0ZM5 19h20v5l10-5v17l-10-5v5H5Z'],
  SHOPEE: ['#ed532c', 'M5 12h6a9 9 0 0 1 18 0h6l-2 24H7Zm10 0h10a5 5 0 0 0-10 0ZM25 18c-8-5-16 3-7 7l4 2c3 2-3 4-7 0l-2 3c9 7 19-2 10-6l-5-2c-2-1 2-4 6-1Z'],
  MERCADO_LIVRE: ['#d6a000', 'M2 20a18 12 0 1 0 36 0a18 12 0 1 0-36 0Zm2-3 9 2 5-3 4 1 4-1 10 1v4l-8-2-6 5-6-4-3 2-9-2Z'],
  MAGALU: ['#0089ef', 'M3 33V10h6v3q6-7 12 0 12-9 15 4v16h-7V19q-3-7-6 0v14h-7V19q-3-7-6 0v14Z'],
  AMAZON: ['#e79216', 'M8 12Q9 2 21 4Q31 5 30 15V26L24 28L22 25Q9 33 8 21Q8 13 23 13Q23 6 15 12ZM23 17Q13 17 16 23Q23 26 23 17ZM3 28Q19 36 34 28Q22 43 3 28ZM29 27Q39 23 36 34L33 28Z'],
  HOTMART: ['#ef5425', 'M21 2Q21 12 30 16C43 34 12 46 6 28Q2 17 13 11L12 18Q20 13 21 2ZM14 25a6 6 0 1 0 12 0a6 6 0 1 0-12 0Z'],
  KIWIFY: ['#20ae6d', 'M3 33C1 11 14 5 37 5C38 29 26 38 8 34L28 14L4 32Z'],
}

export function MarcaIntegracao({ provider }: { provider: string }) {
  const [cor, caminho] = marcas[provider] ?? ['currentColor', 'M6 8h28v24H6Zm4 4v16h20V12Z']
  return <svg aria-hidden="true" width="36" height="36" viewBox="0 0 40 40">
    <path fill={cor} fillRule="evenodd" d={caminho} />
  </svg>
}
