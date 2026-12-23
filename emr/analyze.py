"""Validate original benchmark evidence and derive the comparison. No network."""
import csv, hashlib, json, statistics as st, zipfile
from pathlib import Path
P=Path(__file__).resolve().parent
FILES={'local2':'local2','local8':'local8','local14':'local14','local24':'local24',
       'limited':'bf-jr-0d2419217e54829b','emr':'bf-jr-d980b484adc7b203'}
SIZES=(4,20,42)
def sha(data):return hashlib.sha256(data).hexdigest()
def analyze():
    # Public build requires an explicit input path. Original measurement hash: see README.md.
    jar=P/'bikeflow-emr.jar'
    assert sha(jar.read_bytes())=='804baec3a2f3e726451b91473f099013f9d884d5f6ab632121a144d9b62600ea'
    with zipfile.ZipFile(jar) as z:assert z.read('blocks.tsv')==(P/'blocks.tsv').read_bytes()
    blocks=[r.split('\t') for r in (P/'blocks.tsv').read_text().splitlines()]
    manifest=[r.split('\t') for r in (P/'manifest.tsv').read_text().splitlines()]
    assert len(blocks)==len(manifest)==42
    pos=0
    for i,(a,b,d,n) in enumerate(blocks):
        assert int(a)==pos and manifest[i]==[f'p{i:04d}.csv.gz',d,n]
        pos+=int(b)
    assert pos==120873757
    summary={}
    for size in SIZES:
        proof=(P/'reference'/f'keys-{size}.tsv').read_bytes()
        lines=proof.decode().splitlines()
        keys={k:(int(a),int(b)) for k,a,b in (r.split('\t') for r in lines)}
        assert len(keys)==len(lines) and list(keys)==sorted(keys)
        raw=sum(int(x[3]) for x in blocks[:size])
        valid=keys['Q|valid'][0]
        assert sum(a for k,(a,b) in keys.items() if k.startswith('Q|'))==raw
        for col in [0,1]:assert sum(z[col] for k,z in keys.items() if k.startswith('S|'))==valid
        summary[size]=dict(raw=raw,valid=valid,keys=len(keys),sha256=sha(proof))
    assert summary[42]['valid']==json.loads((P.parent/'results/source.json').read_text(encoding='utf8'))['months'][11]['valid']
    runids=set()
    for group,name in FILES.items():
        file=P/'evidence'/(name+'.csv')
        rows=list(csv.DictReader(file.open(encoding='utf-8-sig')))
        assert [(int(r['round']),int(r['parts'])) for r in rows]==[(0,42),(1,4),(1,20),(1,42),(2,20),(2,42),(2,4),(3,42),(3,4),(3,20)]
        app=rows[0]['app']
        assert app not in runids
        runids.add(app)
        for row in rows:
            size=int(row['parts']); s=summary[size]
            assert row['app']==app and float(row['seconds'])>0
            assert all(row[k]==str(s[k]) for k in ('raw','valid','keys','sha256'))
            assert int(row['maps'])==size and row['reduces']=='8' and row['retries']=='0'
            if group.startswith('local'):
                assert app.startswith('local-') and row['version']=='3.5.1' and row['hosts']=='1'
            else:
                assert name=='bf-'+app and row['version']=='3.5.2-emr-esr-4.12.0'
                assert row['request']=='8' and row['cores']=='2'
                if group=='limited':assert row['executors']==row['hosts']=='1'
                else:assert int(row['hosts'])>1 and int(row['overlap_ms'])>0
        for size in SIZES:
            sample=[r for r in rows if int(r['parts'])==size and r['round']!='0']
            sec=[float(r['seconds']) for r in sample]
            metrics={k:[int(r[k]) for r in sample] for k in ('hosts','executors','overlap_ms','map_max_ms','map_p50_ms','shuffle_bytes','remote_bytes','task_ms','gc_ms')}
            summary[size][group]=dict(app=app,sec=sec,median=st.median(sec),mean=st.mean(sec),**metrics)
    for s in summary.values():
        s['speedup']={k:s[k]['median']/s['emr']['median'] for k in FILES if k!='emr'}
        s['mean_ratio']=s['local24']['mean']/s['emr']['mean']
        s['range']=[min(s['local24']['sec'])/max(s['emr']['sec']),max(s['local24']['sec'])/min(s['emr']['sec'])]
    return summary
if __name__=='__main__':
    summary=analyze()
    for n,s in summary.items():
        print(n,'medians',*(s[k]['median'] for k in FILES),'ratios',s['speedup'],'mean ratio',s['mean_ratio'],'range',s['range'])
    (P/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
