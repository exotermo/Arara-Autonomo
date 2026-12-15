import test from 'node:test'
import assert from 'node:assert/strict'
import {config} from './src/config.ts'
import {validate, register} from './src/waitlist.ts'

test('domínio, contato e frentes', () => {
  assert.equal(config.origin, 'https://' + config.domain)
  assert.equal(config.privacy, 'privacidade@' + config.domain)
  assert.equal(Object.keys(config.services).length, 3)
  assert.ok(config.retentionDays > 0)
})

test('cadastro exige consentimento, valida campos e omite telefone vazio', async t => {
  const form = new FormData()
  form.set('nome',' Ana ')
  form.set('email','ana@example.org')
  form.set('frente','roteiro')
  assert.throws(() => validate(form), /consentimento/)
  form.set('consentimento','on')
  for (const [key,value] of Object.entries({nome:' ', email:'a', frente:'x', site:'bot', whatsapp:'abc'})) {
    const old = form.get(key)
    form.set(key,value)
    assert.throws(() => validate(form))
    old === null ? form.delete(key) : form.set(key,old)
  }
  const request = t.mock.method(globalThis,'fetch', async () => new Response('',{status:503}))
  await assert.rejects(register(form), /Tente novamente/)
  const [url, options] = request.mock.calls[0].arguments
  assert.equal(url,'/api/v1/waitlist')
  assert.equal(options.method,'POST')
  assert.deepEqual(JSON.parse(options.body), {nome:'Ana',email:'ana@example.org',frente:'roteiro',consentimento:true})
  assert.equal(form.get('nome'),' Ana ')
})
