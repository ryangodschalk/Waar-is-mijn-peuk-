"""Voegt verkooppunten (Overture) en openingstijden (OpenStreetMap) samen tot shops.json.
gebruik: shops.py places.parquet uitvoer.json [osm.json [ketens.json [sites.json [wensen.json]]]]"""
import sys, re, json, math, collections, datetime as dt
import pyarrow.parquet as pq, shapely, numpy as np
C=collections.Counter
TAB=re.compile(r'tabak|tabac|sigar|cigar|tobacc?o|smoke ?shop',re.I)
GEMAK=re.compile(r'^(primera|cigo|vivant)\b|\b(primera|cigo)\b',re.I)
MOG=re.compile(r'^(bruna|the read ?shop|readshop|ako)\b',re.I)
NIET=re.compile(r'vinted|coffee ?shop|vape|e-?smok|e-?sig|damp|head ?shop|grow|museum|fabriek|groothandel|philip|phillip|lounge|b\.?a\.?t\b|holding',re.I)
ESIG=re.compile(r'vape|vapor|e-? ?smok|e-? ?sig|damp|coffee ?shop',re.I)
ECHT=re.compile(r'tabak|tobacc?o|sigaar|sigaren|cigars',re.I)
WISSELT=re.compile(r'\[|week|easter|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b')
FUEL=re.compile(r'shell|\bbp\b|esso|total|texaco|\bq8\b|gulf|avia|tamoil|\bok\b|argos|lukoil|\bdca\b|haan|firezone|berkman|fieten|pin ?& ?go|makro|tankstation|benzine|\bog\b|amigo|brand ?oil|van raak|sakko|calpam|supertank|elan|\btotalenergies\b',re.I)
ONBEMAND=re.compile(r'\btango\b|\btinq\b|x-?press|autofood|truck|agri ?go|gt ?24|ifuel|snel ?tank|netto ?tank|super ?tank|tanqyou|onbemand|easy|pin ?& ?go|fieten|makro|laad|charg|adblue|\blpg\b|cng|waterstof|wasstraat|carwash',re.I)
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
    t=pq.read_table(path,columns=['geometry','addresses','names','basic_category','taxonomy','confidence','operating_status','phones','websites'])
    for x in t.to_pylist():
        a=(x['addresses'] or [{}])[0]; n=(x['names'] or {}).get('primary') or ''
        if a.get('country')!='NL' or not n or 'closed' in (x['operating_status'] or ''): continue
        tax=(x['taxonomy'] or {}).get('primary'); c=x['confidence'] or 0
        if x['basic_category']=='gas_station':
            if ONBEMAND.search((x.get('websites') or [''])[0]): continue
            if c<.8 or not FUEL.search(n) or ONBEMAND.search(n): continue
            k=('f',1)
        else:
            k=kind(n)
            if NIET.search(n) or c<.6: continue
            shop=(x['taxonomy'] or {}).get('hierarchy') or ['']
            if tax=='tobacco_shop': k=k or ('t',2)
            elif not k or shop[0]!='shopping': continue
        p=shapely.from_wkb(x['geometry'])
        out.append(dict(n=n,k=k[0],z=k[1],la=p.y,lo=p.x,s=a.get('freeform') or '',c=city(a.get('locality')),p=(x['phones'] or [''])[0],h='',c_=c,w=(x.get('websites') or [''])[0]))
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
        d=dict(n=n,la=c['lat'],lo=c['lon'],s=(t.get('addr:street','')+' '+t.get('addr:housenumber','')).strip(),c=t.get('addr:city',''),p=t.get('phone') or t.get('contact:phone') or '',h=t.get('opening_hours',''),d=t.get('check_date:opening_hours') or t.get('check_date') or '',o=f"{e['type'][0]}{e['id']}",sh=t.get('shop'),w=t.get('website') or t.get('contact:website') or '')
        if t.get('railway')=='station': st.append(d); continue
        sells=t.get('sells:tobacco') or t.get('tobacco')
        if sells=='no': continue
        if t.get('amenity')=='fuel':
            if t.get('access') in('private','no') or t.get('automated')=='yes' and t.get('shop') in(None,'no') or ONBEMAND.search(n+' '+t.get('brand','')+' '+d['w']) or t.get('shop')=='no': continue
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
H24=re.compile(r'^(24/7|(Mo-Su )?00:00-(24:00|23:59))$')
def ketens(A,path,n):
    """tijden van de ketens zelf; 24 uur bij een tankstation zegt alleen iets over de pomp"""
    K=json.load(open(path))['plekken']; f=near(A,400); par=[]
    for i,k in enumerate(K):
        if k['b']=='lukoil' or k['f'] and ONBEMAND.search(k['n']+' '+k['br']): k['weg']=1; continue
        for d,j in f(k['la'],k['lo']):
            a=A[j]
            if (a['k']=='f')!=k['f']: continue
            m=bool(re.search(k['b'],a['n'],re.I))
            if m and d<(150 if k['f'] else 400) or not m and k['f'] and d<50: par.append((not m,d,i,j))
    gk,ga=set(),set()
    for m,d,i,j in sorted(par):
        if i in gk or j in ga: continue
        gk.add(i); ga.add(j); k,a=K[i],A[j]
        for x in 'scp': a[x]=a[x] or k[x]
        a['kt']=1
        if not k['h']: continue
        if k['f'] and H24.match(k['h']):
            if not a['h']: a['h'],a['pomp']='24/7',True
            continue
        if k['f'] and a['h'] and not a.get('pomp'): continue # winkeltijden uit OSM zijn preciezer
        a.update(h=k['h'],pomp=False,d='',u=k['u'],keten=1); n['tijden van keten']+=1
    for i,k in enumerate(K):
        if i in gk or k.get('weg') or not k['h']: continue
        if k['f'] and (H24.match(k['h']) or k['b']=='texaco' or any(A[j]['k']=='f' for d,j in f(k['la'],k['lo']) if d<150)): continue
        A.append(dict(n=k['n'],k='f' if k['f'] else 'g',z=0 if k['b']=='bruna' else 1,la=k['la'],lo=k['lo'],s=k['s'],c=city(k['c']),p=k['p'],h=k['h'],u=k['u'],keten=1,kt=1)); n['nieuw van keten']+=1
    for b in('primera','bruna'):
        if sum(k['b']==b for k in K)<200: continue # lijst onvolledig opgehaald: niets schrappen
        w=[a for a in A if a['k']!='f' and re.match(b,a['n'],re.I) and not a.get('kt') and not a.get('o')]
        n['niet op lijst '+b]=len(w); A=[a for a in A if not any(a is x for x in w)]
    return A
def feestdagen():
    """officiële feestdagen in het komende jaar, waarop openingstijden kunnen afwijken"""
    nu=dt.date.today(); r=[]
    for y in(nu.year,nu.year+1):
        a,b,c=y%19,y//100,y%100; h=(19*a+b-b//4-((b-(b+8)//25+1)//3)+15)%30; l=(32+2*(b%4)+2*(c//4)-h-c%4)%7; m=(a+11*h+22*l)//451; q=h+l-7*m+114
        p=dt.date(y,q//31,q%31+1); k=dt.date(y,4,27); k-=dt.timedelta(k.weekday()==6)
        r+=[dt.date(y,1,1),k,dt.date(y,12,25),dt.date(y,12,26)]+[p+dt.timedelta(n) for n in(0,1,39,49,50)]
    return [d for d in r if nu<=d<=nu+dt.timedelta(366)]
def feest(h):
    """tijden op feestdagen, alleen als de opgave daar zelf iets over zegt"""
    from opening_hours import OpeningHours
    out={}
    for d in feestdagen():
        if not re.search(r'\bPH\b|\b'+d.strftime('%b')+r' 0?'+str(d.day)+r'\b',h) or re.search(r'PH[^;]*"',h): continue
        a=dt.datetime(d.year,d.month,d.day); e=a+dt.timedelta(days=1)
        try: I=list(OpeningHours(h,country='NL').intervals(a,e))
        except Exception: return {}
        out[d.isoformat()]=[[int((b-a).total_seconds()//60),int((min(c or e,e)-a).total_seconds()//60)] for b,c,s,*_ in I if 'open' in str(s).lower()]
    return out
def sleutel(d): return d['w']+' | '+d['s']
def main(pl,out,op=None,kp=None,sp=None,wp=None):
    A=overture(pl); n=C()
    if op:
        B=osm(op); used=set()
        for grp in ('f','tg'):
            a=[d for d in A if d['k'] in grp]; b=[d for d in B if d['k'] in grp]; f=near(b,90 if grp=='f' else 60)
            for dist,i,j in sorted((q,i,j) for i,d in enumerate(a) for q,j in f(d['la'],d['lo'])):
                if 'm' in a[i] or 'm' in b[j]: continue
                a[i]['m']=b[j]['m']=1; o,v=b[j],a[i]; n['samengevoegd '+grp]+=1
                
                for x in 'scpw': o[x]=o[x] or v[x]
                if grp=='f' and ONBEMAND.search(v['n']+' '+v['w']): o['weg']=1
        # pompen: OSM is volledig, losse Overture-treffers zijn vaak kantoren of dubbel
        B=[d for d in B if not d.get('weg')]
        A=B+[d for d in A if 'm' not in d and d['k']!='f']
    if kp: A=ketens(A,kp,n)
    if sp:
        X=json.load(open(sp))
        for d in A:
            r=not d['h'] and d['k']!='f' and X.get(sleutel(d))
            if r and r.get('h'): d.update(h=r['h'],d=r['op'],u=d['w'],keten=2); n['tijden van eigen site']+=1
    if wp: json.dump([dict(k=sleutel(d),w=d['w'],s=d['s'],c=d['c'],n=d['n']) for d in A if d['k']!='f' and d.get('w') and d['s'] and (not d['h'] or d.get('keten')==2)],open(wp,'w'),ensure_ascii=False)
    R=[];W={};weeks=[]
    for d in A:
        w=''
        if d['h']:
            if d['h'] not in W:
                v=week(d['h'])
                if v is None: W[d['h']]=''; n['onleesbaar']+=1
                else: weeks.append([d['h'],v,feest(d['h'])]); n['roosters met feestdagen']+=bool(weeks[-1][2]); W[d['h']]=len(weeks)-1
            w=W[d['h']]
        if d.get('pomp') and w!='' and all(x==[[0,1440]] for x in weeks[w][1]): w=''; d['pomp']=2; n['alleen pomp 24/7']+=1
        n[d['k']]+=1; n[d['k']+' met tijden']+=w!=''
        R.append([d['n'],d['k'],d['z'],round(d['la'],5),round(d['lo'],5),d['s'],d['c'],d['p'],w,d.get('d',''),d.get('o',''),int(d.get('pomp',False)),d['h'] if w!='' and WISSELT.search(d['h']) else '',(d.get('u') or 1) if d.get('keten') else '',d.get('keten',0)])
    json.dump({'made':dt.date.today().isoformat(),'weeks':weeks,'shops':R},open(out,'w'),ensure_ascii=False,separators=(',',':'))
    print(len(R),dict(n))
if __name__=='__main__': main(*sys.argv[1:])
