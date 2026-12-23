"""Two-hour peak net-flow forecast, rolling one peak ahead, no lookahead."""
from annual import *
from scipy.spatial import cKDTree
def make(root):
    cube=np.load(root/'cube.npz')
    dates,wd=cube['dates'],cube['wd']
    active=np.where(cube['total'][:90].sum((0,2))>=300)[0]
    xy=cube['xy3'][active]
    assert np.isfinite(xy).all()
    total=cube['total'][:,active]
    p=cube['peak'][:,:,active].astype(float)
    y=p[:,:,:,1]-p[:,:,:,0]
    prior=np.column_stack([y[:90][wd[:90]].mean(0).T,total[:90].mean(0),total[:90][~wd[:90]].sum(2).mean(0)])
    with threadpool_limits(limits=1):groups=KMeans(4,n_init=10,random_state=42).fit_predict(StandardScaler().fit_transform(prior))
    neighbors=cKDTree(xy).query(xy,7)[1][:,1:]
    weather=read('weather.json')['hourly']
    lookup={d:i for i,d in enumerate(weather['time'])}
    X=[];Y=[];when=[];hist=[]
    flags={'2023-05-29','2023-06-19','2023-07-04','2023-09-04','2023-10-09','2023-11-10','2023-11-23','2023-12-25'}
    for t in range(90,len(wd)):
        if not wd[t]:continue
        last=np.flatnonzero(wd[:t])[-20:]
        day=dt.date.fromisoformat(dates[t])
        for b,h in enumerate([7,17]):
            net=y[last,b]
            moving=net[-5:].mean(0)
            prev=p[last[-5:],b].mean(0)
            a=lookup[f'{day}T{h-2:02}:00']
            temp,rain,wind=[weather[key][a] for key in ['temperature_2m','precipitation','wind_speed_10m']]
            assert str(day)==weather['time'][a][:10]
            rain3=sum(weather['precipitation'][a-2:a+1])
            def col(v):return np.full(len(active),v)
            columns=[col(day.weekday()),col(day.month),col(b),col(str(day) in flags),net[-1],y[t-7,b],net.mean(0),moving,
                     net.std(0),np.median(net,0),prev[:,0],prev[:,1],y[t-1,b],
                     net[-1][neighbors].mean(1),moving[neighbors].mean(1),*xy.T,*np.eye(4)[groups].T,
                     col(temp),col(rain),col(wind),col(rain3)]
            X.append(np.column_stack(columns))
            Y.append(y[t,b])
            when.append([t,b])
            hist.append(np.median(abs(net-np.median(net,0)),0))
    tags='weekday month peak holiday last_workday lag7 mean20 mean5 sd20 median20 out5 in5 lag1 near_last near5 x y group0 group1 group2 group3 temp rain wind rain3'.split()
    X=np.asarray(X,dtype=np.float32).round(4)
    Y=np.asarray(Y,dtype=np.int32)
    when=np.array(when)
    assert np.isfinite(X).all() and X.shape[-1]==len(tags)
    np.savez(root/'features.npz',X=X,Y=Y,when=when,ids=active,hist=hist,groups=groups,tags=tags)
    print(X.shape,flush=True)
    for fold,mask in [('train',when[:,0]<304),('holdout',when[:,0]>=304)]:
        folder=root/fold
        folder.mkdir(exist_ok=True)
        x=X[mask].reshape(-1,len(tags))
        y=Y[mask].ravel() if fold=='train' else np.arange(len(x))
        for i,sl in enumerate(np.array_split(np.arange(len(x)),24 if fold=='train' else 8)):
            np.savetxt(folder/f'part-{i:02}.csv',np.column_stack([y[sl],x[sl]]),fmt='%.8g',delimiter=',')
        print(fold,len(y),flush=True)
if __name__=='__main__':make(Path(sys.argv[1]))
