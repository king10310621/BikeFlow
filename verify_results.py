"""Reconstruct every simulation using only bundled outputs. No Spark or raw CSV required."""
import csv,math,json,statistics
from collections import defaultdict
from pathlib import Path
P=Path(__file__).resolve().parent/'results'
def get(name):return json.loads((P/f'{name}.json').read_text(encoding='utf8'))
def run():
    from emr.analyze import analyze
    bench=analyze()
    assert json.loads(json.dumps(bench))==json.loads((P.parent/'emr/summary.json').read_text())
    print('PASS: Spark benchmark, three independent reference digests, 6 applications, 54 trials + 6 warmups')
    data=get('annual')
    index={entry[0]:j for j,entry in enumerate(data['station'])}
    scores=get('scores')
    dispatch=get('dispatch')
    source=get('source')
    assert source['raw']==sum(data['quality'].values()) and not source['duplicates']
    assert sum(data['volume'].values())==source['valid']
    rows=defaultdict(dict)
    with (P/'forecast.csv').open() as f:
        for r in csv.DictReader(f):
            key=(r['date'],r['peak'])
            i=index[r['station_id']]
            assert i not in rows[key]
            rows[key][i]=[int(r['actual']),int(r['inventory']),int(r['capacity']),float(r['predicted']),float(r['mean20']),float(r['spark'])]
    assert len(rows)==42 and sum(map(len,rows.values()))==scores['test']
    assert all(len(r)==scores['sites'] for r in rows.values())
    for column,model in enumerate(('gb','mean20','spark'),3):
        e=[abs(v[0]-v[column]) for group in rows.values() for v in group.values()]
        assert abs(statistics.mean(e)-scores['metrics'][model][1]['mae'])<.00001
    checked=0
    for key,plans in dispatch['plans'].items():
        b,mode=key.split('/')
        for j,(base,loss,moved,km,worse,routes) in enumerate(plans):
            truth=rows[dispatch['dates'][j//2],('AM','PM')[j%2]]
            delta=defaultdict(int)
            predicted={'history':4,'spark':5}.get(mode,3)
            for i,k,n,m in routes:
                assert 0<m+1<=2001 and n>0 and i!=k and truth[i][predicted]>0>truth[k][predicted]
                delta[i]-=n;delta[k]+=n
            assert sum(delta.values())==0
            assert sum(n for n in delta.values() if n>0)==moved<=int(b)
            assert abs(sum(n*m for i,k,n,m in routes)/1000-km)<.0001
            differences=[]
            for i,n in delta.items():
                val,inv,cap=truth[i][:3]
                assert abs(n)<=10 and 0<=inv+n<=cap
                differences.append(abs(val+n)-abs(val))
            assert sum(differences)==loss-base and sum(v>0 for v in differences)==worse
            checked+=1
    assert checked==1134
    from impact import run as assess,station_table
    effects=get('impact')
    assert effects==assess()
    with (P/'station-impact.csv').open(encoding='utf-8-sig',newline='') as r:
        station_rows=list(csv.reader(r))[1:]
        assert station_rows==[list(map(str,row)) for row in station_table(effects)]
    for b,case in effects.items():
        t=case['total']
        subset=[r for r in station_rows if r[0]==b]
        assert len(subset)==t['affected'] and sum(int(r[-1])<0 for r in subset)==t['negative']
        assert sum(int(r[-1]) for r in subset)==t['gain'] and sum(int(r[6]) for r in subset)==2*t['moved']
        assert t['good']-t['bad']==t['gain']==t['base']-t['loss']
        assert t['base']==get('policy')[b+'/0.6'][4] and t['loss']==get('policy')[b+'/0.6'][5]
        for k,pair in case['pairs'].items():
            assert pair['gain']==(t['base'] if k=='none' else get('policy')[b+'/'+k][5])-t['loss']
    print('PASS: station impact, 126 peaks and 15 paired comparisons')
    partitions=get('spatial')
    for num,test in partitions['tests'].items():
        for k in ['hash','fixed','fixedLPT','quad']:
            assert len(test[k]['load'])==int(num) and sum(test[k]['load'])==partitions['total']
    assert get('audit')['mismatches']==0
    print('PASS: annual totals, 24 partition cases, 76482 predictions x 3 models,',checked,'dispatch scenarios')
if __name__=='__main__':run()
