"""Openingstijden die ketens zelf publiceren, via All the Places (CC0). gebruik: ketens.py uit.json"""
import sys,json,re,urllib.request
from concurrent.futures import ThreadPoolExecutor
SP={'primera_nl':'primera','bruna_nl':'bruna','avia_eu':'avia','shell':'shell','texaco_nl':'texaco','gulf_oil_nl':'gulf','ok_nl':r'\bok\b','haan_nl':'haan','lukoil':'lukoil','exxon_mobil':'esso','bp':r'\bbp\b','total_energies':'total'}
UA={'User-Agent':'tabak-kaart/1.0'}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=120).read()
run=json.loads(get('https://data.alltheplaces.xyz/runs/latest.json')); B=run['output_url'].rsplit('/',1)[0]
def doe(s):
    try: J=json.loads(get(f'{B}/output/{s}.geojson'))
    except Exception as e: print(s,'overgeslagen:',type(e).__name__); return []
    r=[]
    for f in J['features']:
        p=f['properties']; g=f.get('geometry') or {}; c=g.get('coordinates')
        if g.get('type')!='Point' or not(3.3<c[0]<7.3 and 50.7<c[1]<53.6) or p.get('addr:country','NL')!='NL': continue
        st=p.get('addr:street_address') or ' '.join(filter(None,[p.get('addr:street'),p.get('addr:housenumber')]))
        n=p.get('name') or p.get('brand') or ''
        r.append(dict(b=SP[s],n=n,br=p.get('branch') or '',la=c[1],lo=c[0],s=st.title() if st.isupper() else st,c=p.get('addr:city') or '',p=p.get('phone') or '',h=p.get('opening_hours') or '',f=s not in('primera_nl','bruna_nl'),u=p.get('website') or '',g=p.get('shop') or ''))
    print(s,len(r),sum(bool(x['h']) for x in r)); return r
with ThreadPoolExecutor(6) as ex: R=[x for l in ex.map(doe,SP) for x in l]
json.dump({'run':run['run_id'],'plekken':R},open(sys.argv[1],'w'),ensure_ascii=False)
