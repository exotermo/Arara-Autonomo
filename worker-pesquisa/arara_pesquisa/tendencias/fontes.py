"""Coletores oficiais de YouTube e Google Analytics 4.

Nenhum token é persistido. As consultas não são rankings globais completos.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

MAX_BYTES = 5_000_000

class SourceError(RuntimeError):
    pass


def request_json(url, *, headers=None, data=None):
    request = urllib.request.Request(url, data=json.dumps(data).encode('utf-8') if data is not None else None,
                                     headers=headers or {}, method='POST' if data is not None else 'GET')
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = response.read(MAX_BYTES + 1)
            if len(payload) > MAX_BYTES:
                raise SourceError('Resposta excede o tamanho permitido')
            return json.loads(payload)
    except urllib.error.HTTPError as exc:
        raise SourceError(f'API recusou a consulta (HTTP {exc.code})') from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise SourceError(f'Falha de comunicação ou resposta inválida ({type(exc).__name__})') from None


def _query(base, params):
    return base + '?' + urllib.parse.urlencode(params)


def youtube_search(key: str, query: str, days: int, now: datetime, region='BR', limit=10, fetch=request_json):
    if not key or not query.strip() or days not in (7, 30) or not 1 <= limit <= 25:
        raise ValueError('Parâmetros inválidos para YouTube')
    if not re.fullmatch(r'[A-Z]{2}', region):
        raise ValueError('Região inválida')
    after = (now - timedelta(days=days)).astimezone(timezone.utc).isoformat().replace('+00:00','Z')
    headers = {'X-Goog-Api-Key': key, 'Accept':'application/json'}
    root = 'https://www.googleapis.com/youtube/v3/'
    search_url = _query(root + 'search', {'part':'snippet','type':'video','q':query,'regionCode':region,
                         'relevanceLanguage':'pt','order':'viewCount','publishedAfter':after,'maxResults':limit})
    result = fetch(search_url, headers=headers)
    ids = list(dict.fromkeys(item.get('id',{}).get('videoId') for item in result.get('items',[]) if item.get('id',{}).get('videoId')))
    if not ids:
        return []
    details = fetch(_query(root+'videos', {'part':'snippet,statistics','id':','.join(ids),'maxResults':len(ids)}), headers=headers)
    by_id = {item['id']:item for item in details.get('items',[]) if 'id' in item}
    observations=[]
    for rank, video_id in enumerate(ids, 1):
        item=by_id.get(video_id)
        if not item:
            continue
        snippet=item.get('snippet',{}); stats=item.get('statistics',{})
        try: views=int(stats['viewCount']) if 'viewCount' in stats else None
        except (ValueError,TypeError): views=None
        observations.append({'source':'youtube_search', 'query':query, 'window_days':days, 'rank':rank,
            'video_id':video_id,'title':snippet.get('title',''), 'channel':snippet.get('channelTitle',''),
            'published_at':snippet.get('publishedAt'), 'views_total':views,
            'url':'https://www.youtube.com/watch?v='+video_id,
            'observed_at':now.astimezone(timezone.utc).isoformat(),
            'interpretation':'Visualizações totais até a coleta, não visualizações dentro da janela.'})
    return observations


def youtube_chart(key: str, now: datetime, region='BR', limit=10, fetch=request_json):
    if not key or not re.fullmatch(r'[A-Z]{2}',region) or not 1<=limit<=25:
        raise ValueError('Parâmetros inválidos para o ranking YouTube')
    url=_query('https://www.googleapis.com/youtube/v3/videos',{'part':'snippet,statistics','chart':'mostPopular','regionCode':region,'maxResults':limit})
    data=fetch(url,headers={'X-Goog-Api-Key':key,'Accept':'application/json'})
    items=[]
    for rank,item in enumerate(data.get('items',[]),1):
        video_id=item.get('id'); snippet=item.get('snippet',{}); stats=item.get('statistics',{})
        if not isinstance(video_id,str): continue
        try: views=int(stats['viewCount']) if 'viewCount' in stats else None
        except (TypeError,ValueError): views=None
        items.append({'source':'youtube_popular_snapshot','rank':rank,'video_id':video_id,'title':snippet.get('title',''),
            'channel':snippet.get('channelTitle',''),'published_at':snippet.get('publishedAt'),'views_total':views,
            'url':'https://www.youtube.com/watch?v='+video_id,'observed_at':now.astimezone(timezone.utc).isoformat(),
            'interpretation':'Ranking atual por sinais do YouTube; não é ranking semanal/mensal por visualizações.'})
    return items


def ga4_report(token: str, property_id: str, days: int, today: date, fetch=request_json):
    if not token or not re.fullmatch(r'[0-9]+',property_id) or days not in (7,30):
        raise ValueError('Parâmetros inválidos para GA4')
    end=today-timedelta(days=1); start=end-timedelta(days=days-1)
    body={'dateRanges':[{'startDate':start.isoformat(),'endDate':end.isoformat()}],
          'dimensions':[{'name':'pagePath'}],
          'metrics':[{'name':'screenPageViews'},{'name':'activeUsers'}],
          'orderBys':[{'metric':{'metricName':'screenPageViews'},'desc':True}],'limit':'25'}
    data=fetch('https://analyticsdata.googleapis.com/v1beta/properties/'+property_id+':runReport',
               headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'},data=body)
    rows=[]
    for row in data.get('rows',[]):
        dimensions=row.get('dimensionValues',[]); metrics=row.get('metricValues',[])
        if len(dimensions)<1 or len(metrics)<2: continue
        try: views=int(metrics[0]['value']); users=int(metrics[1]['value'])
        except (ValueError,KeyError,TypeError): continue
        rows.append({'path':dimensions[0].get('value',''), 'screen_page_views':views,'active_users':users})
    return {'source':'ga4_owned_property','window_days':days,'start_date':start.isoformat(),'end_date':end.isoformat(),
            'interpretation':'Atividade da propriedade autorizada; não mede tendências públicas.', 'rows':rows,
            'row_count_reported':data.get('rowCount'), 'metadata':data.get('metadata',{})}


def google_trends_rss(now: datetime, region='BR', fetch=None):
    """Snapshot do feed público Em alta; não é histórico semanal ou mensal."""
    import xml.etree.ElementTree as ET
    if not re.fullmatch(r'[A-Z]{2}',region):
        raise ValueError('Região inválida')
    url='https://trends.google.com/trending/rss?'+urllib.parse.urlencode({'geo':region})
    if fetch is None:
        def fetch(address):
            try:
                with urllib.request.urlopen(urllib.request.Request(address,headers={'Accept':'application/rss+xml, application/xml'}),timeout=20) as response:
                    payload=response.read(MAX_BYTES+1)
                    if len(payload)>MAX_BYTES: raise SourceError('Feed excede o tamanho permitido')
                    return payload
            except urllib.error.HTTPError as exc:
                raise SourceError(f'Feed recusou a consulta (HTTP {exc.code})') from None
            except (urllib.error.URLError,TimeoutError,OSError) as exc:
                raise SourceError(f'Falha ao consultar feed ({type(exc).__name__})') from None
    payload=fetch(url)
    if b'<!DOCTYPE' in payload.upper() or b'<!ENTITY' in payload.upper():
        raise SourceError('Feed com declaração XML não permitida')
    try: root=ET.fromstring(payload)
    except ET.ParseError: raise SourceError('Feed XML inválido') from None
    items=[]
    for item in root.findall('./channel/item')[:100]:
        title=(item.findtext('title') or '').strip()
        if not title: continue
        items.append({'source':'google_trends_rss_snapshot','title':title,
            'published_at':item.findtext('pubDate'),
            'approx_traffic':item.findtext('{https://trends.google.com/trending/rss}approx_traffic'),
            'source_url':url,'observed_at':now.astimezone(timezone.utc).isoformat(),
            'interpretation':'Snapshot Em alta, não ranking semanal/mensal nem volume exato.'})
    return items
