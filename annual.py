"""Build annual station-hour cube, preserving year boundary observations separately."""
from pathlib import Path
import datetime as dt,json,sys
import duckdb,numpy as np
from ingest import R,sha
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score
from sklearn.cluster import KMeans
from threadpoolctl import threadpool_limits
out=R/'results'
def save(f,obj):
    (out/f).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
def read(f):return json.loads((out/f).read_text(encoding='utf8'))
def main(root):
    months=[json.loads(f.read_text()) for f in sorted((root/'agg').glob('??/quality.json'))]
    assert len(months)==12
    c=duckdb.connect(config={'threads':3,'memory_limit':'1450MB','temp_directory':str(root/'spill2')})
    for table in ['events','times','locations','grid','od','id']:
        c.read_parquet(str(root/'agg'/'??'/(table+'.parquet')),filename=True).create_view(table)
    def q(s):return c.execute(s).fetchall()
    quality={k:sum(m.get(k,0) for m in months) for k in ['valid','duration','station','time','format','geo','user']}
    n=quality['valid']
    print('quality',quality,flush=True)
    # filename is always agg/MM/table.parquet. Use training archive months for reference geometry.
    c.execute(r"create macro mth(f) as regexp_extract(f,'[/\\]([0-9]{2})[/\\][a-z]+.parquet$',1)::int")
    assert q('select count(distinct mth(filename)) from locations')[0][0]==12
    ids=[r[0] for r in q('select distinct st from locations order by st')]
    idx={s:i for i,s in enumerate(ids)}
    def locations(end):
        xy=np.full((len(ids),2),np.nan)
        for s,lat,lon in q(f'select st,sum(lat)/sum(n),sum(lon)/sum(n) from locations where mth(filename)<={end} group by st'):
            xy[idx[s]]=[(lon+74)*84.3,(lat-40.75)*111.2]
        return xy.round(5)
    xy=locations(12)
    names=dict(q('select st,nm from (select st,nm,sum(n) n from locations group by 1,2) qualify row_number() over(partition by st order by n desc,nm)=1'))
    days=[str(dt.date(2023,1,1)+dt.timedelta(i)) for i in range(365)]
    wd=np.array([dt.date.fromisoformat(day).weekday()<5 for day in days])
    counts=np.zeros((365,24,len(ids),2),np.int32)
    fringe=0
    for m in range(1,13):
        rec=c.execute(f"""select st,(dt-date '2023-01-01') as dayno,hr,o,i from events where mth(filename)={m}""").fetchnumpy()
        s=np.fromiter(map(idx.get,rec['st']),np.int32)
        a=rec['dayno'];ok=(a>=0)&(a<365)
        fringe+=int((rec['o'][~ok]+rec['i'][~ok]).sum())
        counts[a[ok],rec['hr'][ok],s[ok],0]+=rec['o'][ok]
        counts[a[ok],rec['hr'][ok],s[ok],1]+=rec['i'][ok]
    assert counts.sum()+fringe==2*n
    times=q("select dt::varchar,hr,typ,sum(n),sum(ms) from times group by 1,2,3 order by 1,2,3")
    assert sum(t[3] for t in times)==n
    print('stations',len(ids),'boundary',fringe,flush=True)
    peaks=np.stack([counts[:,h:h+2].sum(1,dtype=np.int32) for h in (7,17)],1)
    total=counts.sum(axis=1,dtype=np.int32)
    np.savez(root/'cube.npz',peak=peaks,total=total,ids=ids,dates=days,xy=xy,wd=wd,xy3=locations(3),xy10=locations(10))
    base={'quality':quality,'times':times,'fringe':fringe,'grid':{},'od':{},'volume':{},'clusters':{}}
    hr=[counts[mask].sum(0) for mask in [wd,~wd]]
    base['station']=[[s,names[s] or s,*xy[i].tolist(),*[h[:,i].tolist() for h in hr]] for i,s in enumerate(ids)]
    del counts
    f=peaks[:,:,:,1]-peaks[:,:,:,0]
    features=np.column_stack([f[wd].mean(0).T,total.mean(0),total[~wd].sum(2).mean(0)])
    X=StandardScaler().fit_transform(features)
    with threadpool_limits(limits=1):
        for k in range(3,7):
            km=KMeans(k,n_init=10,random_state=42,max_iter=100).fit(X)
            centers=[[int((km.labels_==j).sum()),*features[km.labels_==j].mean(0).round(3).tolist()] for j in range(k)]
            base['clusters'][k]=dict(centers=centers,labels=km.labels_.tolist(),iterations=int(km.n_iter_),silhouette=round(float(silhouette_score(X,km.labels_)),4))
    for g,x,y,a,b in q('select g,x,y,sum(o),sum(i) from grid group by 1,2,3 order by 1,2,3'):
        base['grid'].setdefault(g,[]).append([x,y,a,b])
    for g,num in q('select g,sum(n) from od group by 1 order by 1'):
        base['volume'][g]=num
        base['od'][g]=[[idx[a],idx[b],v] for a,b,v in q(f"select s,d,sum(n) v from od where g='{g}' and s<>d group by s,d order by v desc,s,d limit 20")]
    assert sum(base['volume'].values())==n
    assert np.array(sum(base['grid'].values(),[]))[:,2:].sum(0).tolist()==[n,n]
    save('annual.json',base)
    print('annual complete',flush=True)
    # Exact independent ID audit, disjoint hash buckets cap memory.
    duplicates=0
    for j in range(8):
        duplicates+=q(f'select count(*)-count(distinct id) from id where hash(id)%8={j}')[0][0]
    assert q('select count(*) from id')[0][0]==sum(quality.values())
    save('source.json',dict(months=months,archive_sha256=sha(root/'2023.zip'),duplicates=duplicates,
         raw=sum(quality.values()),valid=n,bytes=sum(e[0] for m in months for e in m['csv'].values())))
    print('duplicates',duplicates)
if __name__=='__main__':main(Path(sys.argv[1]).resolve())
