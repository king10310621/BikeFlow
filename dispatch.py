"""Risk-adjusted min-cost flow and paired chronological replay."""
from annual import *
from scipy.spatial import cKDTree
from scipy.special import ndtr
from ortools.graph.python.min_cost_flow import SimpleMinCostFlow
import csv
def pairs(xy):
    i,j=cKDTree(xy).query_pairs(2,output_type='ndarray').T
    meters=np.rint(np.linalg.norm(xy[i]-xy[j],axis=1)*1000).astype(int)
    order=np.lexsort((j,i,meters))
    return i[order],j[order],meters[order]
def solve(f,mad,network,budget,inv,cap,lam):
    # f > 0 means net arrivals. Stations with expected arrivals can donate bikes.
    supply=np.minimum(np.minimum(inv,10),np.floor(np.maximum(f,0))).astype(int)
    demand=np.minimum(np.minimum(cap-inv,10),np.floor(np.maximum(-f,0))).astype(int)
    i,j,m=network
    flip=f[i]<0
    a,b=np.where(flip,j,i),np.where(flip,i,j)
    mask=(supply[a]>0)&(demand[b]>0)
    a,b,m=a[mask],b[mask],m[mask]
    if lam is None:
        rows=[]
        for x,y,d in zip(a,b,m):
            n=min(supply[x],demand[y],budget)
            if n:
                rows.append([x,y,n,d])
                budget-=n;supply[x]-=n;demand[y]-=n
                if budget==0:break
        return np.asarray(rows,int).reshape(-1,4)
    src,dst=len(f),len(f)+1
    g=SimpleMinCostFlow()
    arcs=g.add_arcs_with_capacity_and_unit_cost(a,b,np.full(len(a),10),np.rint(m*lam).astype(int))
    for is_src,limit in [(True,supply),(False,demand)]:
        station,unit=np.where(np.arange(10)<limit[:,None])
        gain=2*ndtr((abs(f[station])-unit-.5)/np.maximum(1,1.4826*mad[station]))-1
        start,end=(np.full(len(station),src),station) if is_src else (station,np.full(len(station),dst))
        g.add_arcs_with_capacity_and_unit_cost(start,end,np.ones(len(station),int),-np.rint(1000*gain).astype(int))
    g.add_arc_with_capacity_and_unit_cost(src,dst,budget,0)
    g.set_node_supply(src,budget);g.set_node_supply(dst,-budget)
    assert g.solve()==g.OPTIMAL
    amount=g.flows(arcs)
    return np.column_stack([a,b,amount,m])[amount>0].astype(int)
def replay(root):
    cube=np.load(root/'cube.npz')
    fc=np.load(root/'forecast.npz')
    ids=fc['ids'];when=fc['when']
    net=pairs(cube['xy3'][ids])
    p=cube['peak'];all_net=p[:,:,:,1]-p[:,:,:,0]
    # Synthetic scenario only. Q1 activity supplies a proxy for size, no historical inventory is inferred.
    cap=np.clip(8+2*np.rint(np.sqrt(cube['total'][:90,ids].sum(2).mean(0))),10,48).astype(int)
    inv=cap//2
    spark=np.loadtxt(root/'spark.csv',delimiter=',')
    spark=spark[spark[:,0].argsort(),1].reshape(-1,len(ids))[-len(when):]
    plans={};results=[]
    for s,(t,h) in enumerate(when):
        actual=all_net[t,h]
        assert np.array_equal(actual[ids],fc['truth'][s])
        before=abs(actual).sum()
        date=str(cube['dates'][t])
        best=fc['pred'][s]
        for budget in [100,200,400]:
            policies=[('near',None,best),('history',.6,fc['baseline'][s]),('spark',.6,spark[s])]
            policies.extend((str(l),l,best) for l in [0,.2,.6,1.2,2,4])
            for mode,lam,pred in policies:
                routes=solve(pred,fc['hist'][s],net,budget,inv,cap,lam)
                i,j,n,m=routes.T
                assert n.sum()<=budget and (m<=2000).all() and (pred[i]>0).all() and (pred[j]<0).all()
                change=np.zeros(len(ids),int)
                np.add.at(change,i,-n);np.add.at(change,j,n)
                assert change.sum()==0 and abs(change).max()<=10 and (inv+change>=0).all() and (inv+change<=cap).all()
                loss=abs(actual[ids]+change)-abs(actual[ids])
                record=[int(before),int(before+loss.sum()),int(n.sum()),round(float(m@n)/1000,3),int((loss>0).sum())]
                results.append([date,'AM' if not h else 'PM',budget,mode,*record])
                viz=np.column_stack([ids[i],ids[j],n,m])
                plans.setdefault(f'{budget}/{mode}',[]).append([*record,viz[np.lexsort((m,-n))].tolist()])
        if s%5==0:print(s,date,flush=True)
    with (out/'dispatch.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow('date peak budget policy no_action residual moved bike_km worsened'.split());w.writerows(results)
    summary={}
    for key,rows in plans.items():
        r=np.array([row[:5] for row in rows])
        base,loss,n,km,bad=r.sum(0)
        summary[key]=[round((1-loss/base)*100,4),round(km/len(rows),3),round(n/len(rows),2),int(bad),int(base),int(loss)]
    save('policy.json',summary)
    high=np.argsort(-abs(fc['truth']).mean(0))[:60]
    save('dispatch.json',dict(plans=plans,dates=[cube['dates'][t] for t in when[::2,0]],
        sample=ids[high].tolist(),actual=fc['truth'][:,high].tolist(),pred=fc['pred'][:,high].round(2).tolist(),
        baseline=fc['baseline'][:,high].astype(float).round(2).tolist(),spark=spark[:,high].round(2).tolist()))
    station_ids=cube['ids']
    with (out/'forecast.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow('date peak station_id actual predicted mean20 spark inventory capacity'.split())
        for s,(t,h) in enumerate(when):
            for j,i in enumerate(ids):
                w.writerow([cube['dates'][t],['AM','PM'][h],station_ids[i],fc['truth'][s,j],round(float(fc['pred'][s,j]),5),fc['baseline'][s,j],round(spark[s,j],5),inv[j],cap[j]])
    print(summary)
if __name__=='__main__':replay(Path(sys.argv[1]))
