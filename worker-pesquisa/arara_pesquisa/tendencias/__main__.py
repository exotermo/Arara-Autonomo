"""Gera relatório local por fontes oficiais; credenciais somente em variáveis de ambiente."""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from .fontes import SourceError, youtube_search, youtube_chart, ga4_report, google_trends_rss
from .analise import suggest
from .filtro_compras import CATEGORIAS, filter_items
from .produtos import oportunidades

DEFAULT_QUERIES=['utilidades domésticas','organização da casa','utensílios de cozinha','produtos para limpeza']

def main():
    parser=argparse.ArgumentParser(description='Pesquisa de tendências por semana e mês')
    parser.add_argument('--query',action='append',dest='queries',help='Termo de pesquisa; pode repetir até 5 vezes')
    parser.add_argument('--incluir-descartados',action='store_true',help='Inclui itens sem correspondência no JSON para auditoria')
    parser.add_argument('--categorias',help='Arquivo JSON opcional com categorias e termos')
    parser.add_argument('--region',default='BR',help='Código de região YouTube, padrão BR')
    parser.add_argument('--limit',type=int,default=10,help='Resultados por consulta: 1 a 25')
    parser.add_argument('--google-trends',action='store_true',help='Consultar feed público Em alta')
    parser.add_argument('--youtube',action='store_true',help='Consultar YouTube; requer YOUTUBE_API_KEY')
    parser.add_argument('--ga4',action='store_true',help='Consultar propriedade própria; requer GA4_PROPERTY_ID e GA4_ACCESS_TOKEN')
    args=parser.parse_args()
    queries=args.queries or DEFAULT_QUERIES
    if len(queries)>5 or any(not q.strip() or len(q)>150 for q in queries) or not 1<=args.limit<=25:
        parser.error('Informe até 5 termos não vazios e limite entre 1 e 25')
    if not (args.youtube or args.ga4 or args.google_trends): parser.error('Escolha --google-trends, --youtube e/ou --ga4')
    if args.youtube and not os.environ.get('YOUTUBE_API_KEY'): parser.error('YOUTUBE_API_KEY ausente')
    if args.ga4 and (not os.environ.get('GA4_ACCESS_TOKEN') or not os.environ.get('GA4_PROPERTY_ID')):
        parser.error('GA4_ACCESS_TOKEN e GA4_PROPERTY_ID são necessários')
    categories=CATEGORIAS
    if args.categorias:
        try:
            with open(args.categorias,encoding='utf-8') as file: categories=json.load(file)
            if not isinstance(categories,dict) or not categories or len(categories)>100: raise ValueError()
            for name,terms in categories.items():
                if not isinstance(name,str) or not name.strip() or not isinstance(terms,list) or not terms or len(terms)>200 or any(not isinstance(t,str) or not t.strip() or len(t)>100 for t in terms): raise ValueError()
        except (OSError,ValueError): parser.error('Arquivo de categorias inválido')
    now=datetime.now(timezone.utc)
    report={'generated_at':now.isoformat(),'region':args.region,'youtube_search':[],'youtube_popular_snapshot':[],
            'ga4':[],'google_trends_snapshot':[],'google_trends_collected':False,'errors':[],'not_available':['Google Trends API histórica: acesso alpha necessário',
            'TikTok Research API: não disponível para uso comercial conforme elegibilidade informada'],
            'methodology':{'search':'Vídeos publicados nos últimos 7/30 dias, ordenados por views totais; resultados podem ser incompletos.',
            'chart':'Snapshot atual de popularidade YouTube, não ranking por janela.',
            'ga4':'Dados de propriedade própria; 7/30 dias completos terminando ontem na data UTC da coleta.',
            'no_score':'Não compara ou soma métricas de fontes diferentes automaticamente.'}}
    def run(label, fn, target):
        try: target.extend(fn())
        except (SourceError,ValueError) as exc: report['errors'].append({'source':label,'message':str(exc)})
    if args.google_trends:
        run('google_trends_rss',lambda:google_trends_rss(now,args.region),report['google_trends_snapshot'])
        report['google_trends_collected']=not any(e['source']=='google_trends_rss' for e in report['errors'])
    if args.youtube:
        key=os.environ['YOUTUBE_API_KEY']
        for query in queries:
            for days in (7,30):
                run(f'youtube_search:{query}:{days}',lambda q=query,d=days:youtube_search(key,q,d,now,args.region,args.limit),report['youtube_search'])
        run('youtube_chart',lambda:youtube_chart(key,now,args.region,args.limit),report['youtube_popular_snapshot'])
    if args.ga4:
        for days in (7,30):
            run(f'ga4:{days}',lambda d=days:[ga4_report(os.environ['GA4_ACCESS_TOKEN'],os.environ['GA4_PROPERTY_ID'],d,now.date())],report['ga4'])
    report['filtro_compras']={'metodo':'Correspondência lexical conservadora; revisar contexto e produto, não comprova intenção de compra.', 'fontes':{}}
    discarded={}
    for field in ('google_trends_snapshot','youtube_search','youtube_popular_snapshot'):
        kept,removed=filter_items(report[field],categories)
        report[field]=kept
        report['filtro_compras']['fontes'][field]={'recebidos':len(kept)+len(removed),'mantidos':len(kept),'descartados':len(removed)}
        discarded[field]=removed
    if args.incluir_descartados: report['itens_descartados']=discarded
    report['topic_suggestions']=suggest(queries,report['youtube_search'],report['google_trends_snapshot'])
    report['product_opportunities']=oportunidades(report['youtube_search']+report['youtube_popular_snapshot']+report['google_trends_snapshot'])
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if report['errors']:
        print('Uma ou mais fontes falharam; consulte errors.',file=sys.stderr)
        return 1
    return 0

if __name__=='__main__': sys.exit(main())
