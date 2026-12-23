from annual import *
from sklearn.ensemble import HistGradientBoostingRegressor,RandomForestRegressor
import csv,time
def score(y,p):
    e=y-p
    return {'mae':round(float(abs(e).mean()),5),'rmse':round(float(np.sqrt((e**2).mean())),5),
            'direction':round(float((np.sign(y[abs(y)>=5])==np.sign(p[abs(y)>=5])).mean()),5)}
def run(root):
    a=np.load(root/'features.npz')
    when=a['when'];X=a['X'];Y=a['Y']
    fit=when[:,0]<304
    valid=when[~fit,0]<334
    x=X[fit].reshape(-1,X.shape[-1]);y=Y[fit].ravel()
    test=X[~fit].reshape(-1,X.shape[-1])
    real=Y[~fit]
    preds={'mean20':X[~fit,:,6],'mean5':X[~fit,:,7],'lag7':X[~fit,:,5]}
    for key,cols in [('gb',list(range(25))),('dry',list(range(21))),('nongeo',list(range(13))+list(range(21,25))),('rf',list(range(25)))]:
        f=root/(key+'.npy')
        if not f.exists():
            m=(RandomForestRegressor(random_state=42,n_estimators=24,min_samples_leaf=12,max_depth=15,n_jobs=2,max_samples=.45) if key=='rf'
               else HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=25,min_samples_leaf=80,learning_rate=.08,early_stopping=False,l2_regularization=2,random_state=42))
            m.fit(x[:,cols],y)
            np.save(f,m.predict(test[:,cols]).reshape(real.shape))
        preds[key]=np.load(f)
        print(key,score(real[valid],preds[key][valid]),flush=True)
    s=np.loadtxt(root/'spark.csv',delimiter=',')
    assert np.array_equal(np.sort(s[:,0]),np.arange(real.size))
    preds['spark']=s[s[:,0].argsort(),1].reshape(real.shape)
    rows={k:[score(real[mask],p[mask]) for mask in [valid,~valid]] for k,p in preds.items()}
    winner=min(['gb','spark','rf','mean20','mean5','lag7'],key=lambda k:rows[k][0]['mae'])
    print(winner,rows,flush=True)
    model=preds[winner][~valid]
    truth=real[~valid]
    when=when[~fit][~valid]
    assert np.all(when[::2,0]==when[1::2,0])
    def means(p):return np.abs(truth-p).reshape(len(when)//2,-1).mean(1)
    diff=means(preds['mean20'][~valid])-means(model)
    ci=np.quantile(np.random.default_rng(42).choice(diff,(5000,len(diff))).mean(1),[.025,.975])
    dates=np.load(root/'cube.npz')['dates']
    save('scores.json',dict(winner=winner,metrics=rows,ci=ci.round(5).tolist(),features=a['tags'].tolist(),
         train=len(y),validation=int(real[valid].size),test=truth.size,sites=len(a['ids']),
         daily=[[dates[t],round(float(v),4),round(float(b),4)] for t,v,b in zip(when[::2,0],means(model),means(preds['mean20'][~valid]))]))
    with (out/'scores.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['model','period','mae','rmse','direction_when_abs_at_least_5'])
        for k,metrics in rows.items():
            for m,r in zip(['Nov','Dec'],metrics):w.writerow([k,m,*r.values()])
    np.savez(root/'forecast.npz',when=when,ids=a['ids'],truth=truth,pred=model,baseline=preds['mean20'][~valid],hist=a['hist'][~fit][~valid])
if __name__=='__main__':run(Path(sys.argv[1]))
