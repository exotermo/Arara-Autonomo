"""Resume snapshots locais do Google Trends sem tratá-los como volume de busca."""
import argparse
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path


def aggregate(reports, now):
    out={}
    for days in (7,30):
        start=now-timedelta(days=days)
        terms=defaultdict(set)
        days_observed=set()
        snapshots=0
        for report in reports:
            try: observed=datetime.fromisoformat(report['generated_at'].replace('Z','+00:00')).astimezone(timezone.utc)
            except (KeyError,ValueError,TypeError): continue
            if not start<=observed<=now or report.get('region')!='BR': continue
            # Um relatório sem feed coletado não é uma amostra válida de ausência.
            if not report.get('google_trends_collected'): continue
            snapshots+=1
            day=observed.date().isoformat(); days_observed.add(day)
            for item in report.get('google_trends_snapshot',[]):
                title=item.get('title')
                if isinstance(title,str) and title.strip(): terms[title.strip()].add(day)
        out[str(days)]={'days_observed':len(days_observed),'snapshots':snapshots,
            'terms':[{'term':term,'days_seen':len(dates)} for term,dates in sorted(terms.items(),key=lambda x:(-len(x[1]),x[0]))],
            'interpretation':'Dias distintos em snapshots coletados; não é volume, crescimento nem ranking oficial semanal/mensal.'}
    return out

def main():
    parser=argparse.ArgumentParser(description='Resumo de relatórios JSON já coletados')
    parser.add_argument('directory'); args=parser.parse_args()
    paths=sorted(Path(args.directory).glob('*.json'))
    if len(paths)>1000: parser.error('Diretório excede 1000 relatórios')
    reports=[]; errors=[]
    for path in paths:
        try:
            if path.stat().st_size>5_000_000: raise ValueError('arquivo grande')
            with path.open(encoding='utf-8') as file: data=json.load(file)
            if not isinstance(data,dict): raise ValueError('objeto esperado')
            reports.append(data)
        except (OSError,ValueError) as exc: errors.append({'file':path.name,'error':type(exc).__name__})
    print(json.dumps({'windows':aggregate(reports,datetime.now(timezone.utc)),'errors':errors},ensure_ascii=False,indent=2))
    return 1 if errors else 0
if __name__=='__main__': raise SystemExit(main())
