// Swagger UI da API aberta do Arara (arquivo à parte: a CSP do painel não aceita script inline).
window.ui = SwaggerUIBundle({
  url: '/api/v1/open/openapi.yaml',
  dom_id: '#swagger-ui',
  deepLinking: true,
  docExpansion: 'list',
  defaultModelsExpandDepth: 0,
  persistAuthorization: false,   // a chave de API não fica guardada no navegador
  tryItOutEnabled: false,
  requestInterceptor: (r) => { r.url = r.url.replace('https://SEU-DOMINIO', location.origin); return r },
});
