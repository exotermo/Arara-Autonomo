import { describe, expect, it, vi } from 'vitest'
import { extrasDoPlano, totalPedido } from './comprar'
import { api } from './api'
import { celularValido, mascararCelular } from './paginas/Comprar'
import { lerRota } from './rota'

describe('checkout', () => {
  it('máscara o celular enquanto digita e aceita colar com +55', () => {
    expect(mascararCelular('11')).toBe('(11')
    expect(mascararCelular('1191234')).toBe('(11) 91234')
    expect(mascararCelular('11912345678')).toBe('(11) 91234-5678')
    expect(mascararCelular('+55 11 91234-5678')).toBe('(11) 91234-5678')
    expect(mascararCelular('119123456789999')).toBe('(11) 91234-5678')
  })
  it('só aceita celular com DDD e 9', () => {
    expect(celularValido('(11) 91234-5678')).toBe(true)
    expect(celularValido('5511912345678')).toBe(true)
    expect(celularValido('(11) 3333-4444')).toBe(false)
    expect(celularValido('(01) 91234-5678')).toBe(false)
  })
  it('recibo tem rota pública com o código do pedido', () => {
    expect(lerRota('#/recibo/ARA-7F3K-2Q9M')).toEqual({ pagina: 'recibo', codigo: 'ARA-7F3K-2Q9M' })
    expect(lerRota('#/recibo/ara-7f3k-2q9m')).toEqual({ pagina: 'recibo', codigo: 'ARA-7F3K-2Q9M' })
    expect(lerRota('#/recibo/qualquer')).toEqual({ pagina: 'inicio' })
  })
})

describe('extras do pedido', () => {
  const extras = [
    { code: 'a', nome: 'A', descricao: 'Extra A', precoCentavos: 1250 },
    { code: 'b', nome: 'B', descricao: 'Extra B', precoCentavos: 199 },
  ]

  it('soma em centavos apenas os extras selecionados', () => {
    expect(totalPedido(4999, [])).toBe(4999)
    expect(totalPedido(4999, extras)).toBe(6448)
    expect(totalPedido(4999, [extras[1]])).toBe(5198)
  })

  it('exclui extras do teste e enquanto não há plano', () => {
    expect(extrasDoPlano('teste-1', extras)).toEqual([])
    expect(extrasDoPlano('', extras)).toEqual([])
    expect(extrasDoPlano('criador', extras)).toEqual(extras)
  })

  it('envia os códigos escolhidos e omite a chave quando não há extras', async () => {
    const enviar = vi.fn(async (_url: string, _init: RequestInit) => new Response('{}'))
    vi.stubGlobal('fetch', enviar)
    try {
      for (const codigos of [[], ['b']]) {
        await api.criarPedido('teste@example.com', 'criador', true, '11912345678', false, codigos)
      }
      const pedidos = enviar.mock.calls.map(([, init]) => JSON.parse(String(init.body)))
      expect(pedidos[0]).not.toHaveProperty('extras')
      expect(pedidos[1].extras).toEqual(['b'])
    } finally {
      vi.unstubAllGlobals()
    }
  })
})
