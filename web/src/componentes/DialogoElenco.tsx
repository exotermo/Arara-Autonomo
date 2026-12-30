import { useLayoutEffect, useRef, type ReactNode } from 'react'

export function Dialogo({ titulo, fechar, ocupado, children }: {
  titulo: string; fechar: () => void; ocupado: boolean; children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useLayoutEffect(() => {
    const el = ref.current!
    el.showModal()
    return () => el.close()
  }, [])
  return <dialog className="el-dialogo" ref={ref} aria-label={titulo}
    onCancel={e => { e.preventDefault(); if (!ocupado) fechar() }}>
    <div className="el-linha"><h2>{titulo}</h2>
      <button className="botao" disabled={ocupado} onClick={fechar}>Cancelar</button>
    </div>
    {children}
  </dialog>
}
