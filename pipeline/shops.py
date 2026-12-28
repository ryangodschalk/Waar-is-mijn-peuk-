"""Voegt verkooppunten (Overture) en openingstijden (OpenStreetMap) samen tot shops.json.
gebruik: shops.py places.parquet uitvoer.json [osm.json]"""
import sys, re, json, math, collections, datetime as dt
import pyarrow.parquet as pq, shapely, numpy as np
C=collections.Counter
TAB=re.compile(r'tabak|tabac|sigar|cigar|tobacc?o|smoke ?shop',re.I)
GEMAK=re.compile(r'^(primera|cigo|vivant)\b|\b(primera|cigo)\b',re.I)
MOG=re.compile(r'^(bruna|the read ?shop|readshop|ako)\b',re.I)
NIET=re.compile(r'coffee ?shop|vape|e-?smok|e-?sig|damp|head ?shop|grow|museum|fabriek|groothandel|philip|phillip|lounge|b\.?a\.?t\b|holding',re.I)
ESIG=re.compile(r'vape|vapor|e-? ?smok|e-? ?sig|damp|coffee ?shop',re.I)
ECHT=re.compile(r'tabak|tobacc?o|sigaar|sigaren|cigars',re.I)
WISSELT=re.compile(r'\[|week|easter|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b')
FUEL=re.compile(r'shell|\bbp\b|esso|total|texaco|\bq8\b|gulf|avia|tamoil|\bok\b|argos|lukoil|\bdca\b|haan|firezone|berkman|fieten|pin ?& ?go|makro|tankstation|benzine|\bog\b|amigo|brand ?oil|van raak|sakko|calpam|supertank|elan|\btotalenergies\b',re.I)
ONBEMAND=re.compile(r'\btango\b|\btinq\b|express|onbemand|easy|pin ?& ?go|fieten|makro|laad|charg|adblue|\blpg\b|cng|waterstof|wasstraat|carwash',re.I)
def near(items,r):
    """rooster voor zoeken binnen r meter"""
    G=collections.defaultdict(list); s=r/111000
    for i,p in enumerate(items): G[int(p['la']/s),int(p['lo']/s/1.7)].append(i)
    def f(la,lo):
        a,b=int(la/s),int(lo/s/1.7)
        for x in range(a-1,a+2):
            for y in range(b-1,b+2):
                for i in G.get((x,y),()):
                    d=math.hypot(items[i]['la']-la,(items[i]['lo']-lo)*.615)*111195
                    if d<=r: yield d,i
    return f
def city(c): return c.title().replace("'S-","'s-").replace("'T","'t").replace(' Aan ',' aan ').replace(' Den ',' den ').replace(' Van ',' van ').replace(' De ',' de ') if c and c.isupper() else c or ''
def kind(n):
    if GEMAK.search(n): return 'g',1
    if TAB.search(n): return 't',2
    if MOG.search(n): return 'g',0
def overture(path):
    out=[]
    t=pq.read_table(path,columns=['geometry','addresses','names','basic_category','taxonomy','confidence','operating_status','phones'])
    for x in t.to_pylist():
        a=(x['addresses'] or [{}])[0]; n=(x['names'] or {}).get('primary') or ''
        if a.get('country')!='NL' or not n or 'closed' in (x['operating_status'] or ''): continue
        tax=(x['taxonomy'] or {}).get('primary'); c=x['confidence'] or 0
        if x['basic_category']=='gas_station':
            if c<.8 or not FUEL.search(n) or ONBEMAND.search(n): continue
            k=('f',1)
        else:
            k=kind(n)
            if NIET.search(n) or c<.6: continue
            shop=(x['taxonomy'] or {}).get('hierarchy') or ['']
            if tax=='tobacco_shop': k=k or ('t',2)
            elif not k or shop[0]!='shopping': continue
        p=shapely.from_wkb(x['geometry'])
        out.append(dict(n=n,k=k[0],z=k[1],la=p.y,lo=p.x,s=a.get('freeform') or '',c=city(a.get('locality')),p=(x['phones'] or [''])[0],h='',c_=c))
    out.sort(key=lambda d:-d['c_']); keep=[]; seen=collections.defaultdict(list)
    for d in out:
        q=(round(d['la'],3),round(d['lo'],3)); r=45 if d['k']=='f' else 30; dup=False
        for i in (-1,0,1):
            for j in (-1,0,1):
                for e in seen[round(q[0]+i/1000,3),round(q[1]+j/1000,3)]:
                    if (e['k']=='f')==(d['k']=='f') and math.hypot(e['la']-d['la'],(e['lo']-d['lo'])*.615)*111195<r: dup=True
        if not dup: seen[q].append(d); keep.append(d)
    return keep
def osm(path):
    J=json.load(open(path)); shops=[]; conv=[]; st=[]
    for e in J['elements']:
        t=e.get('tags',{}); c=e.get('center',e)
        if 'lat' not in c: continue
        n=t.get('name') or t.get('brand') or t.get('operator') or ''
        d=dict(n=n,la=c['lat'],lo=c['lon'],s=(t.get('addr:street','')+' '+t.get('addr:housenumber','')).strip(),c=t.get('addr:city',''),p=t.get('phone') or t.get('contact:phone') or '',h=t.get('opening_hours',''),d=t.get('check_date:opening_hours') or t.get('check_date') or '',o=f"{e['type'][0]}{e['id']}",sh=t.get('shop'))
        if t.get('railway')=='station': st.append(d); continue
        sells=t.get('sells:tobacco') or t.get('tobacco')
        if sells=='no': continue
        if t.get('amenity')=='fuel':
            if t.get('access') in('private','no') or t.get('automated')=='yes' and t.get('shop') in(None,'no') or ONBEMAND.search(n) or t.get('shop')=='no': continue
            d.update(k='f',z=1,n=n or 'Tankstation',u=t.get('shop:opening_hours') or t.get('opening_hours:shop') or ''); shops.append(d); continue
        k=kind(n)
        if t.get('shop')=='tobacco': k=k or ('t',2)
        elif t.get('shop') in('newsagent','kiosk'): k=k or (('g',0) if t['shop']=='newsagent' else None)
        if sells=='yes' and not k: k=('g',2)
        if k and (not NIET.search(n) or t.get('shop')=='tobacco' and not (ESIG.search(n) and not ECHT.search(n))): d.update(k=k[0],z=k[1],n=n or 'Tabakszaak'); shops.append(d)
        elif t.get('shop') in('convenience','kiosk'): conv.append(d)
    f=near(conv,60)
    for d in shops:
        if d['k']!='f': continue
        m=sorted(f(d['la'],d['lo']))
        # de winkel telt, niet de pomp: die is vaak 24/7 met pinpas open
        h=next((conv[i]['h'] for _,i in m if conv[i]['h']),'') or d['u']
        d['pomp']=not h and bool(d['h']); d['h']=h or d['h']
    f=near(st,150)
    return [d for d in shops if not(re.match(r'ako|kiosk',d['n'],re.I) and any(True for _ in f(d['la'],d['lo'])))]
def week(h):
    """normale week zonder feestdagen als 7 lijsten [van,tot] in minuten; None = onleesbaar"""
    from opening_hours import OpeningHours
    try: oh=OpeningHours(h)
    except Exception: return None
    out=[]
    base=dt.datetime(2027,1,11)
    for i in range(7):
        a=base+dt.timedelta(days=i); r=[]
        for b,e,s,*_ in oh.intervals(a,a+dt.timedelta(days=1)):
            if 'open' not in str(s).lower(): continue
            r.append([int((b-a).total_seconds()//60),int((min(e or a+dt.timedelta(days=1),a+dt.timedelta(days=1))-a).total_seconds()//60)])
        out.append(r)
    return out
def main(pl,out,op=None):
    A=overture(pl); n=C()
    if op:
        B=osm(op); used=set()
        for grp in ('f','tg'):
            a=[d for d in A if d['k'] in grp]; b=[d for d in B if d['k'] in grp]; f=near(b,90 if grp=='f' else 60)
            for dist,i,j in sorted((q,i,j) for i,d in enumerate(a) for q,j in f(d['la'],d['lo'])):
                if 'm' in a[i] or 'm' in b[j]: continue
                a[i]['m']=b[j]['m']=1; o,v=b[j],a[i]; n['samengevoegd '+grp]+=1
                for x in 'scp': o[x]=o[x] or v[x]
        # pompen: OSM is volledig, losse Overture-treffers zijn vaak kantoren of dubbel
        A=B+[d for d in A if 'm' not in d and d['k']!='f']
        nn=near(A,1)
    R=[];W={};weeks=[]
    for d in A:
        w=''
        if d['h']:
            if d['h'] not in W:
                v=week(d['h'])
                if v is None: W[d['h']]=''; n['onleesbaar']+=1
                else: weeks.append([d['h'],v]); W[d['h']]=len(weeks)-1
            w=W[d['h']]
        if d.get('pomp') and w!='' and all(x==[[0,1440]] for x in weeks[w][1]): w=''; d['pomp']=2; n['alleen pomp 24/7']+=1
        n[d['k']]+=1; n[d['k']+' met tijden']+=w!=''
        R.append([d['n'],d['k'],d['z'],round(d['la'],5),round(d['lo'],5),d['s'],d['c'],d['p'],w,d.get('d',''),d.get('o',''),int(d.get('pomp',False)),d['h'] if w!='' and WISSELT.search(d['h']) else ''])
    json.dump({'made':dt.date.today().isoformat(),'weeks':weeks,'shops':R},open(out,'w'),ensure_ascii=False,separators=(',',':'))
    print(len(R),dict(n))
if __name__=='__main__': main(*sys.argv[1:])
