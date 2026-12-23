"""Recreate upload objects from the 42 December gzip members. No cloud calls."""
from pathlib import Path
import hashlib,sys,shutil,zipfile
here=Path(__file__).resolve().parent
src,out=map(Path,sys.argv[1:])
manifest=(src/'manifest.tsv').read_text(encoding='ascii').splitlines()
if len(manifest)!=42: raise ValueError('Expected December 2023, 42 members')
out.mkdir(parents=True,exist_ok=False)
parts=[]
with (out/'december.bin').open('xb') as f:
    for i,row in enumerate(manifest):
        name,digest,rows=row.split('\t')
        if name!='p%04d.csv.gz'%i: raise ValueError(name)
        data=(src/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest: raise ValueError(name)
        parts.append(f'{f.tell()}\t{len(data)}\t{digest}\t{int(rows)}\n')
        f.write(data)
index=''.join(parts).encode('ascii')
jar=here/'bikeflow-emr.jar'
target=out/jar.name
with zipfile.ZipFile(jar) as z:
    if z.read('blocks.tsv')==index:
        shutil.copyfile(jar,target)
    else:
        # zlib versions may change byte counts. Preserve the class files.
        with zipfile.ZipFile(target,'x') as w:
            for entry in z.infolist():
                w.writestr(entry,index if entry.filename=='blocks.tsv' else z.read(entry))
for p in (target,out/'december.bin'):
    print(p.name,hashlib.sha256(p.read_bytes()).hexdigest())
