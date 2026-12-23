"""Run on an authorized Linux compute host with Hadoop client and GNU sort.
The input directory is uploaded once into a NEW HDFS run directory.
Local-only mode works without Hadoop. No HDFS paths are removed.
"""
import argparse,csv,hashlib,os,re,statistics,subprocess,sys,time
from pathlib import Path
from collections import defaultdict

def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for buf in iter(lambda:f.read(1024*1024),b''):h.update(buf)
    return h.hexdigest()

def canonical(path):
    cmd=[os.getenv('GNU_SORT','sort'),'-T',str(path.parent),'-S','256M',str(path)]
    h=hashlib.sha256()
    with subprocess.Popen(cmd,env=dict(os.environ,LC_ALL='C'),stdout=subprocess.PIPE) as proc:
        for buf in iter(lambda:proc.stdout.read(1024*1024),b''):h.update(buf)
        if proc.wait():raise RuntimeError('GNU sort failed')
    return h.hexdigest()

def summarize(rows):
    base=[r['wall_ms'] for r in rows if r['engine']=='java']
    mid=statistics.median(base)
    print('single-host median ms',mid,'runs',len(base))
    groups=defaultdict(list)
    for r in rows:
        if r['engine']=='yarn':
            groups[(r['reducers'],r['combiner'])].append(r)
    for key,runs in sorted(groups.items()):
        wall=statistics.median(t['wall_ms'] for t in runs)
        print(key,'hosts per run',[t['hosts'] for t in runs],'runs',len(runs),
              'median ms',wall,'median shuffle bytes',statistics.median(int(t['shuffle']) for t in runs),
              'single/cluster',round(mid/wall,3))

def main():
    a=argparse.ArgumentParser()
    a.add_argument('csv',type=Path)
    a.add_argument('run',type=Path,help='new local evidence folder')
    a.add_argument('--hdfs',help='NEW directory under your own HDFS account. Omit for local only')
    a.add_argument('--rounds',type=int,default=3)
    a.add_argument('--reducers',type=int,nargs='+',default=[4])
    a.add_argument('--heap',default='2050m')
    a.add_argument('--split-mib',type=int,default=64)
    a.add_argument('--strategy',choices=['hash','fixed','fixedLPT','quad'],default='hash')
    p=a.parse_args()
    files=sorted(t for t in p.csv.glob('*.csv') if not t.name.startswith('.'))
    if not files or p.rounds<1 or min(p.reducers)<1 or p.split_mib<1:a.error('check files and numeric settings')
    if p.hdfs and not re.fullmatch(r'/[a-zA-Z0-9_./-]+',p.hdfs):a.error('Use an absolute HDFS path')
    jar=Path(__file__).resolve().parents[1]/'bikeflow.jar'
    plans={n:jar.parent/'plans'/(p.strategy+'-'+str(n)+'.tsv') for n in p.reducers} if p.strategy!='hash' else {}
    if plans and not p.hdfs:a.error('Partition plans require --hdfs. For local partition tests use Replay.')
    run=p.run
    run.mkdir(parents=True,exist_ok=False)
    with (run/'manifest.txt').open('w') as log:
        print(sys.argv,file=log)
        for f in files+[jar]+list(plans.values()):print(digest(f),f.name,f.stat().st_size,file=log)
        for cmd in [['java','-version']]+([['hadoop','version'],['hdfs','getconf','-confKey','fs.defaultFS']] if p.hdfs else []):
            subprocess.run(cmd,stdout=log,stderr=log,check=True)
    if p.hdfs:
        new=p.hdfs.rstrip('/')
        if not new or '..' in new.split('/'):raise ValueError('Invalid path')
        root=subprocess.check_output(['hdfs','getconf','-confKey','fs.defaultFS']).decode().strip()
        if not root.startswith(('hdfs://','viewfs://')):raise ValueError(root)
        subprocess.run(['hdfs','dfs','-mkdir',new],check=True)
        src=new+'/input'
        subprocess.run(['hdfs','dfs','-mkdir',src],check=True)
        for f in files:subprocess.run(['hdfs','dfs','-put',str(f),src+'/'],check=True)
        for f in plans.values():subprocess.run(['hdfs','dfs','-put',str(f),new+'/'],check=True)
    rows=[]
    reference=None
    fields='engine trial wall_ms sha256 job reducers combiner job_ms valid map_out combine_out shuffle reduce_out hosts hostnames'.split()
    with (run/'metrics.csv').open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields)
        writer.writeheader()
        for t in range(1,p.rounds+1):
            cases=[(n,s) for n in p.reducers for s in ('on','off')] if p.hdfs else []
            if t%2==0:cases.reverse()
            for n,mode in [(0,'local')]+cases:
                name='run%d-r%d-%s'%(t,n,mode)
                file=run/(name+'.tsv')
                log=run/(name+'.log')
                if n:
                    out=new+'/'+name
                    cmd=['hadoop','jar',str(jar),'BikeJob','-Dmapreduce.framework.name=yarn',
                         '-Dmapreduce.output.fileoutputformat.compress=false',
                         '-Dmapreduce.input.fileinputformat.split.maxsize='+str(p.split_mib*1048576),
                         src,out,str(n),mode]
                    if n in plans:cmd.insert(4,'-Dbikeflow.plan='+root.rstrip('/')+new+'/'+plans[n].name)
                else:
                    cmd=['java','-Xmx'+p.heap,'-cp',str(jar),'Flow',str(p.csv),str(file)]
                with log.open('xb') as stream:
                    start=time.monotonic()
                    subprocess.run(cmd,stdout=stream,stderr=subprocess.STDOUT,check=True)
                    wall=round(1000*(time.monotonic()-start))
                r=dict(engine='yarn' if n else 'java',trial=t,wall_ms=wall)
                if n:
                    line=next(x for x in log.read_text(errors='replace').splitlines() if x.startswith('METRIC\t'))
                    vals=line.split('\t')[1:]
                    if len(vals)!=len(fields)-4 or int(vals[-2])<1:raise ValueError(line)
                    r.update(zip(fields[4:],vals))
                    with file.open('xb') as stream:
                        subprocess.run(['hdfs','dfs','-cat',out+'/part-r-*'],stdout=stream,check=True)
                r['sha256']=canonical(file)
                if reference is None:reference=r['sha256']
                if reference!=r['sha256']:raise ValueError('Output mismatch: '+name)
                writer.writerow(r)
                f.flush()
                rows.append(r)
                print(name,wall,'ms',flush=True)
    summarize(rows)
if __name__=='__main__':main()
