"""Run a clean copy; do not replace reference results. See README."""
from pathlib import Path
import argparse,subprocess,shutil,sys,os
src=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('directory',type=Path,help='NEW directory outside the project')
p.add_argument('--raw',type=Path,help='existing official 2023-citibike-tripdata.zip')
p.add_argument('--jars',type=Path,help='Spark 3.5.1 jars directory (Java 17)')
a=p.parse_args()
target=a.directory.resolve()
if target==src or src in target.parents:raise ValueError('choose a sibling of this folder')
if a.raw and not a.jars:p.error('--raw also needs --jars for the Java partition test and Spark rebuild')
target.mkdir(parents=True,exist_ok=False)
app=target/'BikeFlow2'
shutil.copytree(src,app,ignore=shutil.ignore_patterns('.git','__pycache__','.venv','*.zip'))
work=target/'data';work.mkdir()
os.environ.update(OMP_NUM_THREADS='3',OPENBLAS_NUM_THREADS='1')
def run(*args,log=None):
    print('>',*args,flush=True)
    if log:
        with (app/'results'/log).open('wb') as f:subprocess.run(args,stdout=f,check=True,cwd=app)
    else:subprocess.run(args,check=True,cwd=app)
def py(name,*args):run(sys.executable,'-Bu',name+'.py',*args)
if a.jars:
    jars=a.jars.resolve()
    cp=str(app/'bikeflow.jar')+os.pathsep+str(jars/'*')
if a.raw:
    shutil.copyfile(a.raw,work/'2023.zip')
    py('ingest',work)
    py('annual',work)
    shutil.copyfile(work/'cube.npz',app/'results/cube.npz')
    run('java','-Xmx1350m','-cp',cp,'Verify',work/'csv',work/'check.tsv',log='java.txt')
else:
    shutil.copyfile(src/'results/cube.npz',work/'cube.npz')
py('spatial',work)
if a.jars:
    run('java','-cp',cp,'Replay','results/replay.tsv','plans',log='partition-check.tsv')
if a.raw:py('audit',work)
py('features',work)
if a.jars:
    run(sys.executable,'-Bu','spark_local.py',work,jars,'24',log='spark.txt')
    shutil.copyfile(work/'spark.csv',app/'results/spark.csv')
else:
    shutil.copyfile(src/'results/spark.csv',work/'spark.csv')
py('forecast',work)
py('dispatch',work)
py('impact')
py('verify_results')
py('build')
print('Rebuilt:',app/'BikeFlow.html')
