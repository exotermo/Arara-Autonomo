import {config} from './config.ts'

export function validate(data: FormData) {
  const field = (key: string) => String(data.get(key) ?? '').trim()
  if (field('site')) throw Error('Não foi possível validar o cadastro.')
  const nome = field('nome')
  const email = field('email')
  const whatsapp = field('whatsapp')
  const frente = field('frente')
  const consentimento = data.get('consentimento') === 'on'
  if (!nome) throw Error('Informe seu nome.')
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) throw Error('Confira o e-mail.')
  if (whatsapp && (!/^[+\d() .-]+$/.test(whatsapp) || !/^\d{10,15}$/.test(whatsapp.replace(/\D/g,''))))
    throw Error('Confira o WhatsApp com DDD ou deixe o campo vazio.')
  if (!Object.hasOwn(config.services, frente)) throw Error('Escolha uma opção.')
  if (!consentimento) throw Error('Confirme seu consentimento para entrar na lista.')
  return {nome, email, ...(whatsapp && {whatsapp}), frente, consentimento}
}

export async function register(data: FormData) {
  const body = JSON.stringify(validate(data))
  try {
    const response = await fetch(config.waitlist, {
      method: 'POST', body, headers: {'Content-Type':'application/json'},
      redirect: 'error', signal: AbortSignal.timeout(10000)
    })
    if (!response.ok || response.headers.get('content-type')?.includes('text/html')) throw Error()
  } catch {
    throw Error('Não conseguimos confirmar sua inscrição. Seus dados continuam no formulário. Tente novamente em instantes.')
  }
}
