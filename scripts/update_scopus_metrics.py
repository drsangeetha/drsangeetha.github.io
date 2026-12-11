#!/usr/bin/env python3
"""Update public-facing Scopus article citation counts and journal metrics.
Requires SCOPUS_API_KEY in the environment. Never commit the API key.
"""
import json, os, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
import requests
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
API='https://api.elsevier.com/content'
KEY=os.environ.get('SCOPUS_API_KEY')
if not KEY:
    raise SystemExit('Missing SCOPUS_API_KEY environment variable')
S=requests.Session(); S.headers.update({'X-ELS-APIKey':KEY,'Accept':'application/xml','User-Agent':'AcademicWebsiteMetrics/1.0'})

def get_xml(url, params=None):
    r=S.get(url,params=params,timeout=45)
    if r.status_code==429:
        time.sleep(8); r=S.get(url,params=params,timeout=45)
    r.raise_for_status()
    try:return ET.fromstring(r.content)
    except ET.ParseError as e: raise RuntimeError(f'Unexpected non-XML response from {r.url}: {e}')

def local(tag): return tag.rsplit('}',1)[-1].split(':')[-1].lower().replace('_','').replace('-','')
def first_text(root, names):
    names={n.lower().replace('_','').replace('-','') for n in names}
    for el in root.iter():
        if local(el.tag) in names and el.text and el.text.strip(): return el.text.strip()
    return None

def metric_series(root, wanted):
    vals=[]
    for el in root.iter():
        tag=local(el.tag)
        if tag==wanted.lower().replace('_','').replace('-','') and el.text and el.text.strip():
            year=el.attrib.get('year') or el.attrib.get('metric-year') or el.attrib.get('metricYear')
            try: vals.append((int(year) if year else -1,float(el.text.strip())))
            except ValueError: pass
    if vals:
        vals.sort(key=lambda x:x[0]); y,v=vals[-1]; return {'value':v,'year':y if y>0 else None}
    # Some Serial Title API responses nest values in metric-specific records.
    for el in root.iter():
        if wanted.lower() in local(el.tag):
            candidates=[]
            for child in el.iter():
                if child.text and child.text.strip():
                    try:candidates.append((int(child.attrib.get('year','-1')),float(child.text.strip())))
                    except ValueError:pass
            if candidates:
                candidates.sort(key=lambda x:x[0]); y,v=candidates[-1]; return {'value':v,'year':y if y>0 else None}
    return None

def citation(doi):
    root=get_xml(f'{API}/abstract/citation-count',{'doi':doi})
    doc=next((e for e in root.iter() if local(e.tag)=='document'),root)
    count=first_text(doc,['citation-count','citationCount'])
    scopus_id=first_text(doc,['identifier'])
    if scopus_id and ':' in scopus_id: scopus_id=scopus_id.split(':')[-1]
    eid=first_text(doc,['eid'])
    links={}
    for el in doc.iter():
        if local(el.tag)=='link':
            rel=(el.attrib.get('rel') or '').lower(); href=el.attrib.get('href')
            if href and 'citedby' in rel: links['cited_by_url']=href
            elif href and rel=='scopus': links['scopus_record_url']=href
    if not links.get('scopus_record_url') and eid:
        links['scopus_record_url']=f'https://www.scopus.com/record/display.uri?eid={quote(eid)}&origin=resultslist'
    if not links.get('cited_by_url') and scopus_id:
        links['cited_by_url']=f'https://www.scopus.com/inward/citedby.uri?scp={quote(scopus_id)}&origin=inward'
    try: count=int(count) if count is not None else None
    except ValueError: count=None
    return {'citation_count':count,**links}

def journal_metrics(title):
    root=get_xml(f'{API}/serial/title',{'title':title,'view':'STANDARD','field':'CiteScore,SJR,SNIP'})
    # Search results may contain multiple close matches; select exact case-insensitive title first.
    entries=[e for e in root.iter() if local(e.tag)=='entry'] or [root]
    target=None
    for e in entries:
        t=first_text(e,['title'])
        if t and t.casefold()==title.casefold(): target=e; break
    if target is None: target=entries[0]
    source_id=first_text(target,['source-id','sourceid'])
    result={'citescore':None,'sjr':None,'snip':None,'citescore_year':None,'sjr_year':None,'snip_year':None,'source_id':source_id}
    for key in ('citescore','sjr','snip'):
        item=metric_series(target,key)
        if item:
            result[key]=item['value']; result[key+'_year']=item['year']
    if source_id: result['source_url']=f'https://www.scopus.com/sourceid/{quote(source_id)}'
    return result

def main():
    pubs=json.loads((ROOT/'assets/publications.json').read_text())
    out={'generated_at':datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),'source':'Scopus API','publications':{}}
    journal_cache={}
    failures=[]
    for i,p in enumerate(pubs,1):
        doi=p['doi'].lower()
        record={'title':p['title'],'year':p['year'],'journal':p['journal'],'doi':p['doi'],'citation_count':None}
        try: record.update(citation(p['doi']))
        except Exception as e: failures.append(f"citation {p['doi']}: {e}")
        if p['journal'] not in journal_cache:
            try: journal_cache[p['journal']]=journal_metrics(p['journal'])
            except Exception as e:
                failures.append(f"journal {p['journal']}: {e}"); journal_cache[p['journal']]={}
            time.sleep(.25)
        jm=journal_cache[p['journal']].copy(); jm['retrieved_at']=out['generated_at']
        record['journal_metrics']=jm; record['retrieved_at']=out['generated_at']
        out['publications'][doi]=record
        print(f"[{i}/{len(pubs)}] {p['doi']}: citations={record.get('citation_count')}")
        time.sleep(.25)
    path=ROOT/'assets/publication_metrics.json'
    path.write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
    if failures:
        print('\nWarnings:',*failures,sep='\n- ',file=sys.stderr)
        # Keep partial successful data but fail the job so missing data is visible in Actions.
        raise SystemExit(1)
    print(f'Wrote {path} with {len(out["publications"])} publications')
if __name__=='__main__': main()
