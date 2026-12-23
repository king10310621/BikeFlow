"""Station-level welfare accounting and paired, date-level policy comparisons."""
from pathlib import Path
import csv, json, random
from collections import Counter
from statistics import mean
R=Path(__file__).resolve().parent/'results'
def read(name):return json.loads((R/f'{name}.json').read_text(encoding='utf8'))
def run():
    stations=read('annual')['station']
    lookup={s[0]:i for i,s in enumerate(stations)}
    d=read('dispatch'); dates=d['dates']; plan=d['plans']
    assert len(dates)==21 and len(set(dates))==21
    obs=[{} for _ in range(42)]
    with (R/'forecast.csv').open(encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            j=dates.index(row['date'])*2+['AM','PM'].index(row['peak'])
            obs[j][lookup[row['station_id']]]=int(row['actual'])
    out={}
    for b in [100,200,400]:
        target=plan[f'{b}/0.6']
        details=[]; tot=Counter(); freq=Counter()
        for j,(base,loss,n,km,worse,routes) in enumerate(target):
            delta=Counter()
            for u,v,k,m in routes:delta[u]-=k;delta[v]+=k
            records=[]
            for i,x in delta.items():
                a=obs[j][i];gain=abs(a)-abs(a+x)
                records.append([i,a,x,gain])
                tot[i]+=gain;freq[i]+=1
            benefits=sum(max(z[3],0) for z in records)
            harms=sum(max(-z[3],0) for z in records)
            wins=sum(z[3]>0 for z in records)
            assert benefits-harms==base-loss and worse==sum(z[3]<0 for z in records)
            assert sum(delta.values())==0 and sum(map(abs,delta.values()))==2*n
            details.append(dict(base=base,loss=loss,gain=base-loss,km=km,moved=n,good=benefits,bad=harms,
                  wins=wins,ties=len(records)-wins-worse,hurt=worse,stations=sorted(records,key=lambda r:(r[3],r[0]))))
        stats={k:sum(p[k] for p in details) for k in ('base','loss','gain','moved','good','bad','wins','ties','hurt')}
        assert stats['gain']==sum(tot.values())
        stats.update(affected=len(tot),negative=sum(x<0 for x in tot.values()),positive=sum(x>0 for x in tot.values()),
             repeated=sum(freq[i]>=5 and g<0 for i,g in tot.items()))
        pairs={}
        for mode in ['none','near','history','spark','0']:
            ref=[r[0] for r in target] if mode=='none' else [r[1] for r in plan[f'{b}/{mode}']]
            delta=[x-y[1] for x,y in zip(ref,target)]
            daily=[(x+y)/2 for x,y in zip(delta[::2],delta[1::2])]
            rng=random.Random(42)
            boot=sorted(sum(rng.choices(daily,k=21))/21 for _ in range(5000))
            loo=[(sum(daily)-x)/20 for x in daily]
            pairs[mode]=dict(wins=sum(x>0 for x in delta),ties=delta.count(0),gain=sum(delta),
                avg=round(mean(delta),3),ci=[round(boot[i],3) for i in (124,4874)],
                loo=[round(min(loo),3),round(max(loo),3)],diff=delta)
        out[str(b)]=dict(peaks=details,total=stats,pairs=pairs)
    return out
def station_table(obj):
    stations=read('annual')['station']
    for b,case in obj.items():
        results={}
        for p in case['peaks']:
            for i,actual,moved,gain in p['stations']:
                a=results.setdefault(i,[0]*6)
                a[0]+=1
                a[1]+=gain>0
                a[2]+=gain<0
                a[3]+=abs(moved)
                a[4]+=abs(actual)
                a[5]+=abs(actual+moved)
        for i,a in sorted(results.items(),key=lambda t:(t[1][4]-t[1][5],t[0])):
            code,name=stations[i][:2]
            if name.lstrip().startswith(('=','+','-','@')):name="'"+name
            yield [b,code,name,*a,a[4]-a[5]]

if __name__=='__main__':
    obj=run()
    with (R/'station-impact.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.writer(f)
        writer.writerow('budget station_id name active_peaks improved_peaks worse_peaks bikes_handled active_baseline active_residual net_gain'.split())
        writer.writerows(station_table(obj))
    (R/'impact.json').write_text(json.dumps(obj,separators=(',',':')),encoding='utf8')
    for b,o in obj.items():print(b,o['total'])
    for k,p in obj['200']['pairs'].items():print(k,{a:b for a,b in p.items() if a!='diff'})
    for j in [0,32,33]:print(j,{a:b for a,b in obj['200']['peaks'][j].items() if a!='stations'})
