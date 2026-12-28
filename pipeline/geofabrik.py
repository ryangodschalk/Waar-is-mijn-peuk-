"""Zet een osmium-export om naar dezelfde vorm als het Overpass-antwoord."""
import sys,json,re,shapely
from shapely.geometry import shape
K={'tobacco','newsagent','kiosk','convenience','e-cigarette'}; N=re.compile(r'^(primera|cigo|the read ?shop|bruna|vivant|ako)|tabak|sigar',re.I)
E={}
for l in open(sys.argv[1]):
    if not l.strip(): continue
    f=json.loads(l); t={k:v for k,v in f['properties'].items() if k[0]!='@'}; i=str(f['id'])
    if not(t.get('amenity')=='fuel' or t.get('railway')=='station' or t.get('shop') in K or t.get('shop') and N.search(t.get('name',''))): continue
    ty,n={'n':'node','w':'way','r':'relation','a':'way'}[i[0]],int(i[1:])
    if i[0]=='a': ty,n=('relation' if n%2 else 'way'),n//2 # vlaknummer: 2*id, oneven voor relaties
    x1,y1,x2,y2=shape(f['geometry']).bounds; E[ty,n]={'type':ty,'id':n,'lat':(y1+y2)/2,'lon':(x1+x2)/2,'tags':t}
json.dump({'elements':list(E.values())},open(sys.argv[2],'w'),ensure_ascii=False); print('geofabrik',len(E))
