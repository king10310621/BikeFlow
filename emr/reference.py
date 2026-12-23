"""Independent Python CSV oracle for the distributed job, standard library only."""
from pathlib import Path
from collections import defaultdict
from datetime import datetime
import sys,hashlib,csv,io,gzip,re
here=Path(__file__).resolve().parent
def band(dt):
    return 'AM' if 7<=dt.hour<9 else 'PM' if 17<=dt.hour<19 else 'REST'
def add(r,acc):
    if len(r)!=13 or not r[0].strip():return 'format'
    if not all(re.fullmatch(r'[\w.-]+',r[k],re.ASCII) for k in (5,7)):return 'station'
    try:a,b=map(datetime.fromisoformat,r[2:4])
    except ValueError:return 'time'
    ms=(b-a).total_seconds()*1000
    if not 60000<=ms<=7200000:return 'duration'
    try:x,y,z,w=map(float,r[8:12])
    except ValueError:return 'geo'
    if not (40.45<x<40.95 and 40.45<z<40.95 and -74.3<y<-73.65 and -74.3<w<-73.65):return 'geo'
    if r[-1].strip() not in ('member','casual'):return 'user'
    acc['Q|valid'][1]+=round(ms)
    acc['S|'+r[5]+'|'+band(a)][0]+=1
    acc['S|'+r[7]+'|'+band(b)][1]+=1
    return 'valid'
def main():
    src=Path(sys.argv[1]); dest=Path(sys.argv[2])
    dest.mkdir(exist_ok=False,parents=True)
    acc=defaultdict(lambda:[0,0])
    with src.open('rb') as f:
        for i,line in enumerate((here/'blocks.tsv').read_text().splitlines(),1):
            off,n,digest,rows=line.split('\t')
            assert f.tell()==int(off)
            data=f.read(int(n))
            assert hashlib.sha256(data).hexdigest()==digest
            it=csv.reader(io.TextIOWrapper(io.BytesIO(gzip.decompress(data)),encoding='utf-8-sig',newline=''))
            for j,r in enumerate(it,1):acc['Q|'+add(r,acc)][0]+=1
            assert j==int(rows)
            if i in (4,20,42):
                contents=''.join(f'{k}\t{a}\t{b}\n' for k,(a,b) in sorted(acc.items())).encode()
                (dest/f'keys-{i}.tsv').write_bytes(contents)
                print(i,len(acc),acc['Q|valid'],hashlib.sha256(contents).hexdigest(),flush=True)
        assert not f.read(1)
if __name__=='__main__':main()
