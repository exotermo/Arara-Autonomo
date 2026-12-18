import { describe, expect, it } from 'vitest'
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
