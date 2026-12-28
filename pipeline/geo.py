"""Maakt de kaartondergrond (land, water, wegen, plaatsnamen, postcodes) uit Overture Maps."""
import sys, json, math, collections, time
import numpy as np, shapely
from shapely import wkb
import pyarrow.dataset as ds, pyarrow.fs as fs, pyarrow.compute as pc
OUT=sys.argv[1]; REL=sys.argv[2] if len(sys.argv)>2 else '2026-12-16.0'
s=fs.S3FileSystem(anonymous=True,region='us-west-2'); F=pc.field
BB=(F('bbox','xmax')>3.3)&(F('bbox','xmin')<7.3)&(F('bbox','ymax')>50.7)&(F('bbox','ymin')<53.6)
def get(p,c,f=None):
    t=time.time(); T=ds.dataset(f'overturemaps-us-west-2/release/{REL}/{p}',filesystem=s,format='parquet').to_table(columns=c,filter=BB if f is None else BB&f)
    print(p,T.num_rows,round(time.time()-t),flush=True); return T
def geoms(T): return shapely.from_wkb(np.array(T['geometry'].to_pylist(),dtype=object))
def enc(coords,p=1e5):
    out=[];px=py=0
    for x,y in coords:
        X=round(x*p);Y=round(y*p)
        for v in (Y-py,X-px):
            v=~(v<<1) if v<0 else v<<1
            while v>=32: out.append(chr((32|(v&31))+63)); v>>=5
            out.append(chr(v+63))
        px,py=X,Y
    return ''.join(out)
def dump(n,o): json.dump(o,open(f'{OUT}/{n}','w'),ensure_ascii=False,separators=(',',':'))
def polys(g,tol,mn):
    r=[]
    for a in shapely.get_parts(shapely.simplify(g,tol)):
        if a.geom_type=='Polygon' and a.area>mn: r.append([enc(a.exterior.coords)]+[enc(i.coords) for i in a.interiors if shapely.Polygon(i).area>mn])
    return r
A=get('theme=divisions/type=division_area',['geometry','names'],(F('country')=='NL')&(F('subtype')=='country')&(F('is_land')==True))
nl=shapely.union_all(geoms(A)); box=shapely.box(3.2,50.7,7.4,53.7); nl=shapely.intersection(nl,box)
W=get('theme=base/type=water',['geometry','subtype'],((F('bbox','xmax')-F('bbox','xmin'))>0.008))
g=geoms(W); m=np.isin(shapely.get_type_id(g),[3,6]); g=shapely.make_valid(g[m]); sub=np.array(W['subtype'].to_pylist())[m]
g=g[(sub!='ocean')&shapely.intersects(g,nl)]
g=shapely.intersection(shapely.simplify(g,2e-4),nl.buffer(.02))
base={'land':polys(nl,4e-4,1e-5),'water':[p for x in g for p in polys(x,3e-4,4e-6)]}
D=get('theme=divisions/type=division',['geometry','subtype','class','names','population'],(F('country')=='NL')&F('subtype').isin(['locality','localadmin','neighborhood','macrohood']))
pl={}
for x,h in zip(D.to_pylist(),geoms(D)):
    n=(x['names'] or {}).get('primary')
    if not n or x['subtype']!='locality': continue
    k=(n,round(h.x,1),round(h.y,1)); v=[n,round(h.x,4),round(h.y,4),x['population'] or 0,x['class'] or '']
    if k not in pl or pl[k][3]<v[3]: pl[k]=v
A=get('theme=addresses/type=address',['geometry','postcode'],F('country')=='NL')
g=geoms(A); pcs=np.array([(p or '')[:4] for p in A['postcode'].to_pylist()]); u,i=np.unique(pcs,return_inverse=True)
x,y=shapely.get_x(g),shapely.get_y(g); pcl=[]
for k,c in enumerate(u):
    if len(c)==4 and c.isdigit():
        pass
o=np.argsort(i,kind='stable'); st=np.searchsorted(i[o],np.arange(len(u)+1))
for k,c in enumerate(u):
    if len(c)==4 and c.isdigit(): q=o[st[k]:st[k+1]]; pcl.append([c,round(float(np.median(x[q])),4),round(float(np.median(y[q])),4)])
dump('places.json',{'places':sorted(pl.values(),key=lambda v:-v[3]),'pc4':pcl})
CL=['motorway','trunk','primary','secondary','tertiary','unclassified','residential','living_street','pedestrian']
R=get('theme=transportation/type=segment',['geometry','class'],F('class').isin(CL))
g=geoms(R); c=np.array(R['class'].to_pylist()); shapely.prepare(nl)
mid=shapely.line_interpolate_point(g,.5,normalized=True); k=shapely.contains(nl,mid); g,c,mid=g[k],c[k],mid[k]
print('wegen',len(g)); base['roads']=[]
hi=np.isin(c,CL[:2]); 
def merged(gs,tol): return [enc(l.coords) for l in shapely.get_parts(shapely.simplify(shapely.line_merge(shapely.union_all(gs)),tol)) if len(l.coords)>1]
base['roads']=merged(g[hi],2e-4); dump('base.json',base)
L={'primary':0,'secondary':0,'tertiary':1}
T=collections.defaultdict(lambda:[[],[],[],[]]); s2=shapely.simplify(g,2.5e-5)
lx=np.floor(shapely.get_x(mid)/.25).astype(int); ly=np.floor(shapely.get_y(mid)/.15).astype(int)
for a,cl,X,Y in zip(s2,c,lx,ly): T[X,Y][3 if cl in CL[:2] else L.get(cl,2)].append(a)
import os,glob
for f in glob.glob(f'{OUT}/roads/*.json'): os.remove(f)
for (X,Y),v in T.items():
    # straten aaneenrijgen per tegel; tekst per regel zodat het bestand leesbaar te splitsen is
    dump(f'roads/{X}_{Y}.json',[[enc(l.coords) for l in shapely.get_parts(shapely.line_merge(shapely.multilinestrings(b)))] if b else [] for b in v])
dump('roads.json',sorted(f'{a}_{b}' for a,b in T))
