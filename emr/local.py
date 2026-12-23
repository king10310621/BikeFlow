"""python local.py <jars> <input-directory> <cores> . Use JDK 17, Spark 3.5.x."""
import sys,os,subprocess
from pathlib import Path
jars,root,cores=sys.argv[1:]; root=Path(root).resolve()
jar=root/'bikeflow-emr.jar'
if not jar.exists():jar=Path(__file__).with_name('bikeflow-emr.jar').resolve()
pkgs='java.lang java.lang.invoke java.lang.reflect java.io java.net java.nio java.util java.util.concurrent java.util.concurrent.atomic sun.nio.ch sun.nio.cs sun.security.action sun.util.calendar'
cmd=['java','-Xmx2000m','-XX:ActiveProcessorCount='+str(max(3,int(cores))),'-Dspark.master=local['+cores+']','-Dspark.ui.enabled=false','-Dspark.driver.host=127.0.0.1','-Dspark.driver.bindAddress=127.0.0.1','-Dspark.local.dir='+str(root.parent/'tmp')]
cmd+=['--add-opens=java.base/'+p+'=ALL-UNNAMED' for p in pkgs.split()]
cmd+=['-cp',str(jar)+os.pathsep+str(Path(jars).resolve()/'*'),'PeakCloud',str(root)]
subprocess.run(cmd,check=True)
