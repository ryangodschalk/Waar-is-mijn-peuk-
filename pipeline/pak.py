"""Bundelt wegtegels per 2x2 tot minder bestanden. gebruik: pak.py site/data (na geo.py)"""
import sys,json,glob,os,collections
D=sys.argv[1];B=collections.defaultdict(dict)
for f in glob.glob(D+'/roads/*.json'):
    k=os.path.basename(f)[:-5];x,y=map(int,k.split('_'));B[f'{x//2}-{y//2}'][k]=json.load(open(f))
for k,v in B.items():
    with open(f'{D}/w{k}.json','w') as o: o.write('{'+',\n'.join(json.dumps(a)+':'+json.dumps(b,separators=(',',':')) for a,b in v.items())+'}')
