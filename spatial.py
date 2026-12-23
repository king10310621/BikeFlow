"""Station-event partition plans learned through October; replay November-December."""
from annual import *
from scipy.spatial import cKDTree
import time,math,statistics,collections
def jhash(s):
    a=0
    for v in s:a=(31*a+ord(v)) & 0x7fffffff
    return a
def split(xy,weights,limit):
    def build(x,y,w,ix):
        node=[x,y,w,[],[]]
        if weights[ix].sum()<=limit or w<=.125 or len(ix)<2:
            node[3]=ix.tolist()
        else:
            half=w/2
            code=(xy[ix,0]>=x+half).astype(int)+2*(xy[ix,1]>=y+half)
            for j in range(4):
                if (code==j).any():node[4].append(build(x+j%2*half,y+j//2*half,half,ix[code==j]))
        return node
    return build(-32,-32,64,np.where(weights>0)[0])
def leaves(q):
    if not q[4]:yield q
    for node in q[4]:yield from leaves(node)
def query(q,x,y,r):
    a,b,w,ids,children=q
    if a>x+r or b>y+r or a+w<x-r or b+w<y-r:return []
    return ids if not children else [i for t in children for i in query(t,x,y,r)]
def cell(point):return tuple(np.floor(point*2).astype(int))
def bench(xy):
    # Exact Euclidean range, 500 centers sampled with replacement, all station locations.
    grid=collections.defaultdict(list)
    for i,p in enumerate(xy):grid[cell(p)].append(i)
    tree=split(xy,np.ones(len(xy)),12)
    kd=cKDTree(xy)
    pts=xy[np.random.default_rng(42).choice(len(xy),500)]
    def exact(ids,p):
        a=np.asarray(ids,dtype=int)
        return sorted(a[np.sum((xy[a]-p)**2,axis=1)<=1].tolist())
    def fixed(p):
        x,y=cell(p)
        return exact([i for a in range(x-2,x+3) for b in range(y-2,y+3) for i in grid.get((a,b),[])],p)
    def quad(p):return exact(query(tree,*p,1),p)
    def scan(p):return np.flatnonzero(np.sum((xy-p)**2,axis=1)<=1).tolist()
    def kdtree(p):return sorted(kd.query_ball_point(p,1))
    check=[scan(p) for p in pts]
    times={}
    for method in [scan,fixed,quad,kdtree]:
        runs=[]
        for _ in range(5):
            start=time.perf_counter()
            matches=[method(p) for p in pts]
            runs.append(round((time.perf_counter()-start)*1000,3))
            assert matches==check
        times[method.__name__]=runs
    return times
def compute(root):
    a=np.load(root/'cube.npz')
    ids=a['ids'];xy=a['xy10']
    weights=a['total'].sum(2)
    hist=weights[:304].sum(0)
    future=weights[304:].sum(0)
    assert np.isfinite(xy[hist>0]).all() and np.abs(xy[hist>0]).max()<32
    cells=collections.defaultdict(list)
    for i in np.where(hist>0)[0]:cells[cell(xy[i])].append(int(i))
    result={'benchmark':bench(a['xy']),'unknownEvents':int(future[hist==0].sum()),'total':int(future.sum()),'tests':{}}
    plans=R/'plans';plans.mkdir(exist_ok=True)
    for count in [2,4,6,8,10,16]:
        # Fixed grid hash and LPT use the same 500 m cells. Quadtree uses ~32 leaves per partition.
        q=split(xy,hist,hist.sum()/(32*count))
        def assign(blocks):
            mapping={}
            load=[0]*count
            for ix in sorted(blocks,key=lambda ix:-hist[ix].sum()):
                p=min(range(count),key=lambda j:load[j])
                load[p]+=hist[ix].sum()
                mapping.update(dict.fromkeys(ix,p))
            return mapping
        fallback=np.array([jhash(s)%count for s in ids])
        grid={i:jhash(f'{x},{y}')%count for (x,y),ix in cells.items() for i in ix}
        qt=assign([leaf[3] for leaf in leaves(q)])
        test={}
        for key,route in [('hash',{}),('fixed',grid),('fixedLPT',assign(cells.values())),('quad',qt)]:
            mapping=np.array([route.get(i,h) for i,h in enumerate(fallback)])
            if key!='hash':
                with (plans/f'{key}-{count}.tsv').open('w',encoding='ascii',newline='\n') as f:
                    print(count,file=f)
                    for i,j in sorted(route.items()):print(ids[i],j,sep='\t',file=f)
            v=np.bincount(mapping,weights=future,minlength=count).astype(int)
            assert v.sum()==future.sum()
            test[key]=dict(load=v.tolist(),L=round(v.max()/v.mean(),5),cv=round(v.std()/v.mean(),5))
        test['leaves']=[[x,y,w,qt[ix[0]],int(hist[ix].sum())] for x,y,w,ix,_ in leaves(q)]
        result['tests'][count]=test
        print(count,[v['L'] for k,v in test.items() if k!='leaves'])
    save('spatial.json',result)
    with (out/'replay.tsv').open('w',encoding='ascii',newline='\n') as f:
        for s,n in zip(ids,future):print(s,n,sep='\t',file=f)
if __name__=='__main__':compute(Path(sys.argv[1]))
