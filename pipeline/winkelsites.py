"""Leest openingstijden van de eigen site van een winkel. Houdt zich aan robots.txt, 1 bezoek per seconde per site.
gebruik: winkelsites.py wensen.json sites.json (vorige uitkomsten blijven 60 dagen geldig)"""
import sys,json,re,time,html,datetime as dt,urllib.request,urllib.parse,urllib.robotparser,collections
from concurrent.futures import ThreadPoolExecutor
UA='tabak-kaart/1.0'; OVERZICHT={'www.cigo.nl':r'/winkel/[^/]+'}; D=['Mo','Tu','We','Th','Fr','Sa','Su']
NL=['ma(?:andag)?','di(?:nsdag)?','wo(?:ensdag)?','do(?:nderdag)?','vr(?:ijdag)?','za(?:terdag)?','zo(?:ndag)?']
DAG=re.compile(r'(?<![a-z])(?:'+'|'.join(f'({d})' for d in NL)+r')(?![a-z])\.?',re.I)
TIJD=re.compile(r'(?<!\d)([01]?\d|2[0-4])(?:[.:h]([0-5]\d))?\s*(?:uur|u)?\s*(?:-|–|—|tot(?: en met)?|t/m)\s*([01]?\d|2[0-4])(?:[.:h]([0-5]\d))?(?!\d)',re.I)
def fmt(w):
    if sum(x is not None for x in w)<5 or not any(w): return ''
    out=[];i=0
    while i<7:
        j=i
        while j<6 and w[j+1]==w[i]: j+=1
        if w[i]: out.append((D[i] if i==j else D[i]+'-'+D[j])+' '+','.join(f'{a//60:02}:{a%60:02}-{b//60:02}:{b%60:02}' for a,b in w[i]))
        i=j+1
    return '; '.join(out)
def goed(a,b): return 5*60<=a<b<=24*60 and b-a>=60
def jsonld(t):
    W=set()
    def loop(o):
        if isinstance(o,list): [loop(x) for x in o]
        elif isinstance(o,dict):
            s=o.get('openingHoursSpecification'); w=[None]*7
            for r in (s if isinstance(s,list) else [s] if s else []):
                if not isinstance(r,dict) or r.get('validFrom'): continue
                dd=r.get('dayOfWeek') or []
                for d in dd if isinstance(dd,list) else [dd]:
                    d=str(d).rsplit('/',1)[-1][:2]
                    if d not in D: continue
                    m=[re.match(r'(\d\d?):(\d\d)',str(r.get(k) or '')) for k in('opens','closes')]
                    i=D.index(d); w[i]=w[i] or []
                    if all(m):
                        a,b=(int(x[1])*60+int(x[2]) for x in m)
                        if goed(a,b): w[i].append((a,b))
            f=fmt([x if x is None else tuple(sorted(x)) for x in w])
            if f: W.add(f)
            [loop(v) for v in o.values()]
    for m in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>',t,re.S|re.I):
        try: loop(json.loads(m))
        except Exception: pass
    return W
def tekst(t):
    t=re.sub(r'<(script|style)\b.*?</\1>',' ',t,flags=re.S|re.I); return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',t)))
def dagen(t):
    """blokken met opeenvolgende dagnamen; een blok telt pas met minstens vijf dagen"""
    M=list(DAG.finditer(t)); W=set(); w=[None]*7; last=-1; vast=None
    def klaar():
        nonlocal w,last
        f=fmt(w)
        if f: W.add(f)
        w=[None]*7; last=-1
    for i,m in enumerate(M):
        d=m.lastindex-1; e=M[i+1].start() if i+1<len(M) else len(t); s=t[m.end():min(e,m.end()+70)]
        if vast is None and i+1<len(M) and re.fullmatch(r'\s*(-|–|t/m|tot en met)\s*',t[m.end():M[i+1].start()]): vast=d; continue
        a=d if vast is None else vast; vast=None
        if a<=last: klaar()
        r=[]
        for x in TIJD.finditer(s):
            p,q=int(x[1])*60+int(x[2] or 0),int(x[3])*60+int(x[4] or 0)
            if goed(p,q): r.append((p,q))
        if r or re.search(r'gesloten|dicht|closed',s,re.I):
            for k in range(a,d+1): w[k]=tuple(r[:2] if len(r)>1 and r[1][0]>=r[0][1] else r[:1])
            last=d
        elif last>=0: klaar()
    klaar(); return W
kaal=lambda s:re.sub(r'[^a-z0-9]','',s.lower())
def lees(t,straat):
    tx=tekst(t); m=re.match(r"(.*?)\s*(\d+)",straat); k=kaal(tx)
    # alleen tijden gebruiken als het adres van deze winkel op de pagina staat
    if not m or kaal(m[1]+m[2]) not in k: return '','adres niet op pagina'
    W=jsonld(t) or dagen(tx)
    return (W.pop(),'ok') if len(W)==1 else ('','geen tijden' if not W else 'meerdere roosters')
def main(wp,sp):
    W=json.load(open(wp)); S=json.load(open(sp)); nu=dt.date.today().isoformat(); oud=(dt.date.today()-dt.timedelta(60)).isoformat()
    H=collections.defaultdict(list); C=collections.Counter()
    for x in W:
        u=x['w'] if '://' in x['w'] else 'http://'+x['w']; h=urllib.parse.urlsplit(u).netloc.lower()
        if h and not re.search(r'facebook|instagram|google|detelefoongids|tripadvisor',h): H[h].append((u,x))
    def host(kv):
        h,L=kv; r=[]; cache={}; rb=urllib.robotparser.RobotFileParser()
        op=lambda u:urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':UA}),timeout=15)
        try: rb.parse(op(urllib.parse.urljoin(L[0][0],'/robots.txt')).read(200000).decode('utf8','replace').splitlines())
        except urllib.error.HTTPError as e:
            if e.code in(401,403) or e.code>=500: return [(x,'','robots.txt dicht') for _,x in L]
            rb.allow_all=True
        except Exception: return [(x,'','onbereikbaar') for _,x in L]
        index=[]
        if h in OVERZICHT:
            todo=[urllib.parse.urljoin(L[0][0],q) for q in('/sitemap_index.xml','/sitemap.xml','/wp-sitemap.xml')]; gezien=set()
            while todo and len(gezien)<12:
                v=todo.pop(0)
                if v in gezien or not rb.can_fetch(UA,v): continue
                gezien.add(v)
                try: loc=re.findall(r'<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]\s]+)',op(v).read(5000000).decode('utf8','replace'))
                except Exception: continue
                index+=[q for q in loc if re.search(OVERZICHT[h],q) and not q.endswith('.xml') and q not in index]
                todo=[q for q in loc if q.endswith('.xml') and re.search('winkel|store|page',q)]+todo
            index=index[:300]; print(h,'winkelpaginas',len(index),[q.rsplit('/',1)[-1] for q in gezien])
            for v in index:
                try:
                    if rb.can_fetch(UA,v): time.sleep(1); cache[v]=op(v).read(3000000).decode('utf8','replace')
                except Exception: pass
        for u,x in L:
            z=next((q for q in (lees(cache[v],x['s']) for v in index if v in cache) if q[1]=='ok'),None)
            if z: r.append((x,*z)); continue
            try:
                if not rb.can_fetch(UA,u): r.append((x,'','robots.txt')); continue
                if u not in cache:
                    time.sleep(1); q=op(u); cache[u]=q.read(3000000).decode(q.headers.get_content_charset() or 'utf8','replace')
                a=lees(cache[u],x['s'])
                if a[1]!='ok':
                    # adres of tijden staan vaak op de contactpagina: hooguit vier links op dezelfde site volgen
                    alt=[]
                    for y,z in re.findall(r'<a\b[^>]*href=["\']([^"\'#]+)[^>]*>(.*?)</a>',cache[u],re.S|re.I):
                        v=urllib.parse.urljoin(u,html.unescape(y)).split('#')[0]
                        if urllib.parse.urlsplit(v).netloc.lower().removeprefix('www.')==h.removeprefix('www.') and re.search(r'contact|openingstijd|winkel|vestiging|over-ons',v+' '+tekst(z),re.I) and v not in alt and v!=u and not re.search(r'winkelwagen|winkelmand|\.(pdf|jpg|png)$',v): alt.append(v)
                    alt.sort(key=lambda v:not re.search('contact|openingstijd',v,re.I)); samen=cache[u]
                    for v in alt[:4]:
                        if not rb.can_fetch(UA,v): continue
                        if v not in cache:
                            time.sleep(1); q=op(v); cache[v]=q.read(3000000).decode(q.headers.get_content_charset() or 'utf8','replace')
                        b=lees(cache[v],x['s'])
                        if b[1]!='ok' and len(L)==1: b=lees(samen+cache[v],x['s']) # adres en tijden op twee pagina's
                        if b[1]=='ok': a=b; break
                        if b[1]=='meerdere roosters': a=b
                r.append((x,*a))
            except Exception: r.append((x,'','onbereikbaar'))
        return r
    with ThreadPoolExecutor(12) as ex:
        for l in ex.map(host,H.items()):
            if len(l)>2: print(urllib.parse.urlsplit(l[0][0]['w']).netloc,dict(collections.Counter(z for *_,z in l)))
            for x,h,z in l:
                C[z]+=1
                if h: S[x['k']]={'h':h,'op':nu}
                elif z in('geen tijden','meerdere roosters','adres niet op pagina','robots.txt'): S.pop(x['k'],None)
    S={k:v for k,v in sorted(S.items()) if v['op']>=oud}
    json.dump(S,open(sp,'w'),ensure_ascii=False,indent=0); print('winkelsites',len(W),dict(C),'bewaard',len(S))
if __name__=='__main__': main(*sys.argv[1:])
