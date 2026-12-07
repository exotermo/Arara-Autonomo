"""Ordenação auditável de temas por sinais observados, sem inventar vendas."""
import re
import unicodedata

STOP={'para','com','por','uma','das','dos','que','the','de','do','da','em','e','a','o'}
def tokens(text):
    text=unicodedata.normalize('NFKD',text.lower())
    text=''.join(c for c in text if not unicodedata.combining(c))
    return {t for t in re.findall(r'[a-z0-9]+',text) if len(t)>2 and t not in STOP}

def suggest(queries, youtube, trends):
    suggestions=[]
    for query in queries:
        q=tokens(query)
        if not q: continue
        evidence=[]
        weekly=[x for x in youtube if x.get('query')==query and x.get('window_days')==7]
        monthly=[x for x in youtube if x.get('query')==query and x.get('window_days')==30]
        matched=[x for x in trends if len(q & tokens(x.get('title',''))) >= min(2,len(q))]
        if weekly: evidence.append({'source':'youtube_search_7d','count':len(weekly),'urls':[x['url'] for x in weekly[:3]]})
        if monthly: evidence.append({'source':'youtube_search_30d','count':len(monthly),'urls':[x['url'] for x in monthly[:3]]})
        if matched: evidence.append({'source':'google_trends_snapshot','terms':[x['title'] for x in matched[:3]],'url':matched[0]['source_url']})
        if not evidence: continue
        # O score mede presença nos resultados consultados, não volume ou crescimento.
        score=min(len(weekly),10)*3 + min(len(monthly),10)*2 + min(len(matched),5)*10
        suggestions.append({'topic':query,'score':score,'score_definition':'Presença de evidências nas consultas; não mede vendas nem crescimento.',
                            'evidence':evidence,'status':'HIPOTESE_PARA_REVISAO',
                            'limitations':['Não há estimativa de vendas ou comissão.', 'Fontes podem ser incompletas e conter ruído.']})
    return sorted(suggestions,key=lambda item:(-item['score'],item['topic']))
