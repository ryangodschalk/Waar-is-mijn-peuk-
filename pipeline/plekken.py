"""Haalt de Overture-plekken voor Nederland uit de nieuwste uitgave."""
import sys,pyarrow.dataset as ds,pyarrow.fs as fs,pyarrow.compute as pc,pyarrow.parquet as pq
s=fs.S3FileSystem(anonymous=True,region='us-west-2'); F=pc.field
R=max(f.path for f in s.get_file_info(fs.FileSelector('overturemaps-us-west-2/release')) if f.type==fs.FileType.Directory)
f=(F('bbox','xmax')>3.3)&(F('bbox','xmin')<7.3)&(F('bbox','ymax')>50.7)&(F('bbox','ymin')<53.6)
T=ds.dataset(R+'/theme=places/type=place',filesystem=s,format='parquet').to_table(columns=['geometry','addresses','names','basic_category','taxonomy','confidence','operating_status','phones','websites'],filter=f)
pq.write_table(T,sys.argv[1]); print(R,T.num_rows)
