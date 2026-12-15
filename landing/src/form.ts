import {register} from './waitlist.ts'

const modal = document.querySelector('dialog')!
const form = document.querySelector('form')!
const message = modal.querySelector('output')!
const fields = form.querySelector('fieldset')!
const service = form.querySelector('select')!

for (const button of document.querySelectorAll<HTMLButtonElement>('[data-service]')) {
  button.addEventListener('click', () => {
    if (fields.hidden) {
      fields.hidden = false
      message.textContent = ''
    }
    service.value = button.dataset.service!
    modal.showModal()
  })
}
modal.querySelector('button')!.onclick = () => modal.close()

form.onsubmit = async event => {
  event.preventDefault()
  if (fields.disabled) return
  const data = new FormData(form)
  fields.disabled = true
  message.textContent = 'Enviando…'
  try {
    await register(data)
    form.reset()
    fields.hidden = true
    message.textContent = 'Você entrou na lista! Vamos avisar quando essa opção estiver disponível.'
  } catch (error) {
    message.textContent = (error as Error).message
  } finally {
    fields.disabled = false
  }
}
