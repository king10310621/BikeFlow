"""Run the exact same Java Spark job with embedded Spark, Java 17."""
import os,sys,subprocess
from pathlib import Path
root=Path(__file__).parent.resolve()
work=Path(sys.argv[1]).resolve()
jars=Path(sys.argv[2]).resolve()
packages='java.lang java.lang.invoke java.lang.reflect java.io java.net java.nio java.util java.util.concurrent java.util.concurrent.atomic sun.nio.ch sun.nio.cs sun.security.action sun.util.calendar'
cmd=['java','-Xmx2250m','-XX:ActiveProcessorCount=4','-Dspark.ui.enabled=false','-Dspark.driver.host=127.0.0.1',
     '-Dspark.driver.bindAddress=127.0.0.1','-Dspark.local.dir='+str(work/'spark-tmp')]
cmd+=['--add-opens=java.base/'+p+'=ALL-UNNAMED' for p in packages.split()]
cmd+=['-cp',str(root/'bikeflow.jar')+os.pathsep+str(jars/'*'),'Forecast',str(work/'train'),str(work/'holdout'),str(work/'spark.csv'),sys.argv[3] if len(sys.argv)>3 else '24']
subprocess.run(cmd,check=True)
