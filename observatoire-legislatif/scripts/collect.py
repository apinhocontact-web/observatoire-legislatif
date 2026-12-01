"""Collecte initiale des flux RSS publics du Sénat. Python standard uniquement."""
import json, re, unicodedata, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin

FEEDS = {'Sénat — derniers textes':'https://www.senat.fr/rss/textes.rss'}
THEMES = {'Finances locales':r'finances|fiscal|budget|dmto|fctva|cpeb|dotation|collectivites', 'Autonomie et handicap':r'autonomie|handicap|dependance|grand age|ehpad|\bapa\b|\bpch\b', 'Protection de l’enfance':r'enfance|mineurs|assistants familiaux|aide sociale', 'Insertion':r'insertion|\brsa\b|pauvrete|solidarite', 'Territoires':r'departement|decentralisation|territorial|rural|college|route|mobilite|sdis|logement|habitat'}
def fold(s):return ''.join(c for c in unicodedata.normalize('NFD',s.lower()) if unicodedata.category(c)!='Mn')
def classify(title):
    s=fold(title); budget=bool(re.search(r'loi (?:de financement de la securite sociale|de finances)|\bplfss\b|\bplf\b',s)); themes=[k for k,v in THEMES.items() if re.search(v,s)];return ('budget' if budget else 'laws'),themes

def parse_feed(raw, source, base):
    root=ET.fromstring(raw); rows=[]
    for item in root.findall('.//item'):
        title=(item.findtext('title') or '').strip(); url=urljoin(base,(item.findtext('link') or '').strip()); date=(item.findtext('pubDate') or '').strip()
        if not title or not url.startswith('https://'):continue
        category,themes=classify(title)
        if not themes and category!='budget':continue
        try:date=parsedate_to_datetime(date).date().isoformat()
        except (ValueError,TypeError):date=''
        rows.append(dict(title=title,url=url,source=source,date=date,category=category,themes=themes))
    return rows

def main():
    p=Path(__file__).resolve().parents[1]/'docs/data.json';old=json.loads(p.read_text());items={x['url']:x for x in old['items']};errors=[];success=0
    for source,url in FEEDS.items():
        try:
            with urlopen(Request(url,headers={'User-Agent':'Observatoire-legislatif/0.1'}),timeout=45) as r:raw=r.read(8_000_000)
            rows=parse_feed(raw,source,url);items.update({x['url']:x for x in rows});success+=1
        except Exception as e:errors.append(f'{source}: {type(e).__name__}')
    p.write_text(json.dumps({'updated':datetime.now(timezone.utc).isoformat(timespec='minutes') if success else old['updated'],'items':sorted(items.values(),key=lambda x:x['date'],reverse=True),'errors':errors},ensure_ascii=False,indent=2)+'\n')
    if not success:raise SystemExit('Aucun flux récupéré ; les données existantes sont conservées.')
if __name__=='__main__':main()
