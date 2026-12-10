"""Envia candidato explicitamente selecionado para a API local do Arara."""
import argparse
import json
import os
import urllib.request
import uuid
from urllib.parse import urlsplit

def build_payload(candidate):
    if not isinstance(candidate, dict): raise ValueError('Candidato inválido')
    name=candidate.get('name'); url=candidate.get('product_url'); source=candidate.get('source_url')
    if not all(isinstance(x,str) and x for x in (name,url,source)): raise ValueError('Candidato incompleto')
    for item in (url,source):
        parsed=urlsplit(item)
        if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError('URL deve ser HTTPS e sem credenciais')
    return {'name':name, 'productUrl':url, 'sourceUrl':source,
            'priceText':candidate.get('price_text'), 'availabilityText':candidate.get('availability_text')}

def main():
    parser=argparse.ArgumentParser(description='Submete um candidato à aprovação humana')
    parser.add_argument('json_file'); parser.add_argument('project_id',type=uuid.UUID); parser.add_argument('--index',type=int,default=0)
    args=parser.parse_args()
    token=os.environ.get('ARARA_API_TOKEN','')
    if len(token)<32: parser.error('ARARA_API_TOKEN ausente ou inválido')
    with open(args.json_file,encoding='utf-8') as file: data=json.load(file)
    if args.index<0 or args.index>=len(data['candidates']): parser.error('Índice inválido')
    payload=build_payload(data['candidates'][args.index])
    from .verificar_produto import verify, HOSTS
    if urlsplit(payload['productUrl']).hostname in HOSTS:
        report=verify(payload['productUrl'],payload['name'])
        if report['status']!='PRONTO_PARA_APROVACAO':
            parser.error('Submissão interrompida: '+report['motivo'])
        facts=report['evidencia']
        payload.update(priceText=facts['preco'],availabilityText=facts['disponibilidade'])
    url='http://127.0.0.1:8085/api/v1/projects/'+str(args.project_id)+'/candidate'
    request=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(request,timeout=10) as response:
        print(response.read().decode())

if __name__=='__main__': main()
