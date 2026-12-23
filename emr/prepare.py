"""Split flat Citi Bike CSV files into independent input partitions. Python 3.8+."""
from pathlib import Path
import sys, gzip, hashlib
root=Path(sys.argv[1])
dest=Path(sys.argv[2])
files=sorted(root.glob('*.csv'))
if not files: raise SystemExit('No CSV inputs')
dest.mkdir(parents=True,exist_ok=False)
entries=[]
for f in files:
    with f.open('rb') as src:
        if not src.readline().decode('utf-8-sig').startswith('ride_id,'): raise ValueError(f)
        while True:
            data=src.read(10*1024*1024)
            if not data: break
            if not data.endswith(b'\n'): data+=src.readline()
            name='p%04d.csv.gz'%len(entries)
            packed=gzip.compress(data,compresslevel=1,mtime=0)
            (dest/name).write_bytes(packed)
            entries.append((name,hashlib.sha256(packed).hexdigest(),data.count(b'\n')+int(not data.endswith(b'\n'))))
with (dest/'manifest.tsv').open('w',encoding='ascii',newline='\n') as f:
    for a,b,c in entries: print(a,b,c,file=f,sep='\t')
print('Partitions:',len(entries),'rides:',sum(e[2] for e in entries))
