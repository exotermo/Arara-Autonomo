const domain = 'DOMINIO'
export const config = {
  name: 'Arara',
  domain,
  origin: `https://${domain}`,
  privacy: `privacidade@${domain}`,
  retentionDays: 90,
  launched: false,
  order: '/pedido',
  waitlist: '/api/v1/waitlist',
  demo: '/demo.mp4',
  captions: '/demo.vtt',
  law: 'https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm',
  services: {
    roteiro: 'Vídeo 3D por roteiro',
    postagem: 'Vídeo 3D com link de venda e postagem',
    itens: 'IA que escolhe os itens da semana'
  }
}
