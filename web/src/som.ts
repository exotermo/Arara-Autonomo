const chave = 'arara.som'
let ativo = true
try { ativo = localStorage.getItem(chave) !== 'off' } catch { /* Armazenamento bloqueado. */ }

export const somAtivo = () => ativo

export function mudarSom(valor: boolean) {
  ativo = valor
  try {
    localStorage.setItem(chave, valor ? 'on' : 'off')
    return true
  } catch { return false }
}

let contexto: AudioContext | undefined

export function tocarClique(evento: MouseEvent) {
  if (!ativo || !evento.isTrusted || !(evento.target instanceof Element)) return
  // Um clique no rótulo também dispara um clique no controle associado.
  const controle = evento.target.closest('label')?.control
  if (controle && !controle.contains(evento.target) && !evento.target.closest('a, button')) return

  try {
    const ctx = contexto ??= new AudioContext()
    if (ctx.state !== 'running') void ctx.resume().catch(() => {})
    const inicio = ctx.currentTime
    const tom = ctx.createOscillator()
    const volume = ctx.createGain()
    tom.frequency.setValueAtTime(1050, inicio)
    tom.frequency.exponentialRampToValueAtTime(480, inicio + .035)
    volume.gain.setValueAtTime(0, inicio)
    volume.gain.linearRampToValueAtTime(.055, inicio + .002)
    volume.gain.exponentialRampToValueAtTime(.0001, inicio + .043)
    tom.connect(volume).connect(ctx.destination)
    tom.start(inicio)
    tom.stop(inicio + .045)
  } catch { /* A interface continua funcionando sem saída de áudio. */ }
}
