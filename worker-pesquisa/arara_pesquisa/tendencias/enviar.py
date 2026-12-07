"""Envia uma sugestão escolhida, com evidências, à API local e à fila de aprovação."""
import argparse
import hashlib
import json
import os
import urllib.error
import urllib.request

def build_submission(report,index):
    suggestions=report.get('topic_suggestions',[])
    if type(index) is not int or index<0 or index>=len(suggestions): raise ValueError('Índice de sugestão inválido')
    suggestion=suggestions[index]; topic=suggestion.get('topic'); observed=report.get('generated_at')
    if not isinstance(topic,str) or not topic.strip() or not isinstance(observed,str): raise ValueError('Tema ou data ausente')
    matches=[]; seen=set(); by_window={7:0,30:0}
    for item in report.get('youtube_search',[]):
        if item.get('query')!=topic or item.get('window_days') not in (7,30): continue
        if by_window[item['window_days']]>=4: continue
        url=item.get('url'); title=item.get('title'); stamp=item.get('observed_at')
        if not all(isinstance(x,str) and x for x in (url,title,stamp)): continue
        key=('youtube_search',url,item['window_days'])
        if key in seen: continue
        seen.add(key); by_window[item['window_days']]+=1
        matches.append({'source':'youtube_search','url':url,'title':title[:250], 'observedAt':stamp,'windowDays':item['window_days'], 'viewsTotal':item.get('views_total'), 'rank':item.get('rank'), 'publishedAt':item.get('published_at')})
        if len(matches)>=8: break
    for item in report.get('google_trends_snapshot',[]):
        if item.get('title') not in [t for e in suggestion.get('evidence',[]) for t in e.get('terms',[])]: continue
        url=item.get('source_url'); title=item.get('title'); stamp=item.get('observed_at')
        if not all(isinstance(x,str) and x for x in (url,title,stamp)): continue
        key=('google_trends_rss_snapshot',url,title)
        if key in seen: continue
        seen.add(key); matches.append({'source':'google_trends_rss_snapshot','url':url,'title':title[:250],'observedAt':stamp,'windowDays':None})
        if len(matches)>=10: break
    if not matches: raise ValueError('Sugestão sem evidências completas no relatório')
    return {'topic':topic, 'observedAt':observed,'evidence':matches}

def main():
    parser=argparse.ArgumentParser(description='Encaminha sugestão selecionada para aprovação')
    parser.add_argument('report'); parser.add_argument('--index',type=int,default=0); parser.add_argument('--analysis',help='JSON da análise Lumi da mesma sugestão')
    args=parser.parse_args()
    token=os.environ.get('ARARA_API_TOKEN','')
    if len(token)<32: parser.error('ARARA_API_TOKEN ausente ou inválido')
    with open(args.report,encoding='utf-8') as file: report=json.load(file)
    payload=build_submission(report,args.index)
    if args.analysis:
        from .lumi import validate_analysis
        with open(args.analysis,encoding='utf-8') as file: result=json.load(file)
        if result.get('model')!='ceia-research/lumi-4b' or result.get('topic')!=payload['topic'] or result.get('evidence')!=payload['evidence']:
            parser.error('Análise não corresponde às evidências da sugestão')
        a=validate_analysis(result.get('analysis'),len(payload['evidence']))
        payload['analysis']={'model':result['model'],'decision':a['decisao'],'justification':a['justificativa'],
                             'evidenceIds':a['evidencias'],'cautions':a['cautelas']}
    body=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    key=hashlib.sha256(body).hexdigest()
    req=urllib.request.Request('http://127.0.0.1:8085/api/v1/research-submissions',data=body,
        headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','Idempotency-Key':key},method='POST')
    try:
        with urllib.request.urlopen(req,timeout=10) as res: print(res.read().decode())
    except urllib.error.HTTPError as exc:
        parser.exit(1,f'API recusou a sugestão: HTTP {exc.code}\n')

if __name__=='__main__': main()
