import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.zip.GZIPInputStream;
import org.apache.spark.SparkConf;
import org.apache.spark.api.java.JavaSparkContext;
import org.apache.spark.scheduler.*;
import org.apache.spark.util.SerializableConfiguration;
import org.apache.hadoop.fs.*;
import scala.Tuple2;

public class PeakCloud {
    static String sha(byte[] data)throws Exception{
        StringBuilder h=new StringBuilder();
        for(byte b:MessageDigest.getInstance("SHA-256").digest(data))h.append(String.format("%02x",b&255));
        return h.toString();
    }
    static Iterator<Tuple2<String,long[]>> block(String spec,String root,SerializableConfiguration conf)throws Exception{
        String[] f=spec.split("\t");
        long offset=Long.parseLong(f[0]);byte[] b=new byte[Integer.parseInt(f[1])];
        if(root.startsWith("oss://")){
            Path p=new Path(root+"/december.bin");
            try(FSDataInputStream in=p.getFileSystem(conf.value()).open(p)){
                in.seek(offset);in.readFully(b);
            }
        }else{
            try(RandomAccessFile in=new RandomAccessFile(new File(root,"december.bin"),"r")){
                in.seek(offset);in.readFully(b);
            }
        }
        if(!sha(b).equals(f[2]))throw new IOException("Invalid input hash at "+offset);
        Map<String,long[]> m=new HashMap<>();
        Flow.Sink sink=(k,a,z)->{
            if(k.startsWith("S|")){
                int i=k.lastIndexOf('|');
                k=k.substring(0,k.indexOf('|',2)+1)+Flow.band(Integer.parseInt(k.substring(i+1)));
            }else if(!k.startsWith("Q|"))return;
            long[] n=m.computeIfAbsent(k,key->new long[2]);n[0]+=a;n[1]+=z;
        };
        long rows=0;
        try(BufferedReader in=new BufferedReader(new InputStreamReader(new GZIPInputStream(new ByteArrayInputStream(b),65536),StandardCharsets.UTF_8))){
            String line;while((line=in.readLine())!=null){Flow.map(line,sink);rows++;}
        }
        if(rows!=Long.parseLong(f[3]))throw new IOException("Row mismatch");
        List<Tuple2<String,long[]>> pairs=new ArrayList<>();
        m.forEach((k,n)->pairs.add(new Tuple2<>(k,n)));return pairs.iterator();
    }
    static class Audit extends SparkListener {
        List<TaskInfo> maps=new ArrayList<>();
        long shuffle,remote,taskMs,gc;int failed,red;
        public synchronized void onTaskEnd(SparkListenerTaskEnd e){
            if(!e.taskInfo().successful()){failed++;return;}
            if("ShuffleMapTask".equals(e.taskType()))maps.add(e.taskInfo());else red++;
            if(e.taskMetrics()!=null){
                taskMs+=e.taskMetrics().executorRunTime();
                shuffle+=e.taskMetrics().shuffleWriteMetrics().bytesWritten();
                remote+=e.taskMetrics().shuffleReadMetrics().remoteBytesRead();
                gc+=e.taskMetrics().jvmGCTime();
            }
        }
        synchronized String flush(){
            Set<String> hosts=new HashSet<>(),ex=new HashSet<>();long overlap=0,max=0;
            List<Long> lengths=new ArrayList<>();
            int concurrency=0;
            for(TaskInfo a:maps){
                hosts.add(a.host());ex.add(a.executorId());max=Math.max(max,a.duration());lengths.add(a.duration());
                int concurrent=0;
                for(TaskInfo b:maps){
                    if(b.launchTime()<=a.launchTime()&&b.finishTime()>a.launchTime())concurrent++;
                    if(!a.host().equals(b.host()))overlap=Math.max(overlap,Math.min(a.finishTime(),b.finishTime())-Math.max(a.launchTime(),b.launchTime()));
                }
                concurrency=Math.max(concurrency,concurrent);
            }
            Collections.sort(lengths);
            long median=lengths.isEmpty()?0:lengths.get(lengths.size()/2);
            String metrics=maps.size()+","+red+","+ex.size()+","+hosts.size()+","+overlap+","+concurrency+","+shuffle+","+remote+","+taskMs+","+gc+","+median+","+max+","+failed;
            maps.clear();shuffle=remote=taskMs=gc=0;failed=red=0;return metrics;
        }
    }
    public static void main(String[] args)throws Exception{
        if (args.length != 1 || args[0].trim().isEmpty())
            throw new IllegalArgumentException("Supply a local input directory or your own oss://bucket/prefix");
        String root=args[0];
        final long begin=System.nanoTime();
        List<String> specs=new ArrayList<>();
        try(BufferedReader m=new BufferedReader(new InputStreamReader(PeakCloud.class.getResourceAsStream("/blocks.tsv"),"UTF-8"))){
            String line;while((line=m.readLine())!=null)specs.add(line);
        }
        SparkConf cfg=new SparkConf().setAppName("BikeFlow-December");
        try(JavaSparkContext sc=new JavaSparkContext(cfg)){
            sc.setLogLevel("WARN");
            String id=sc.sc().applicationId().replaceAll("[^A-Za-z0-9_.-]","_");
            String file=root+"/bf-"+id+".csv";
            System.out.println("BF_BEGIN "+id+" "+sc.sc().version()+" "+file);
            Audit a=new Audit();sc.sc().addSparkListener(a);
            SerializableConfiguration conf=new SerializableConfiguration(sc.hadoopConfiguration());
            StringBuilder out=new StringBuilder("app,version,request,cores,round,parts,seconds,raw,valid,keys,sha256,maps,reduces,executors,hosts,overlap_ms,peak_tasks,shuffle_bytes,remote_bytes,task_ms,gc_ms,map_p50_ms,map_max_ms,retries\n");
            Map<Integer,String> proofs=new HashMap<>();
            int[][] plan={{42},{4,20,42},{20,42,4},{42,4,20}};
            for(int r=0;r<plan.length;r++)for(int count:plan[r]){
                if((System.nanoTime()-begin)/1e9>1200)throw new IOException("20 min experiment budget reached");
                List<String> in=new ArrayList<>(specs.subList(0,count));
                long raw=0;for(String v:in)raw+=Long.parseLong(v.split("\t")[3]);
                long t=System.nanoTime();
                Map<String,long[]> data=sc.parallelize(in,count).flatMapToPair(v->block(v,root,conf))
                    .reduceByKey((x,y)->new long[]{x[0]+y[0],x[1]+y[1]},8).collectAsMap();
                double seconds=(System.nanoTime()-t)/1e9;
                sc.sc().listenerBus().waitUntilEmpty(30000L);
                String stats=a.flush();long dep=0,ret=0,quality=0;
                StringBuilder totals=new StringBuilder();
                for(String k:new TreeSet<>(data.keySet())){
                    long[] z=data.get(k);
                    if(k.startsWith("S|")){dep+=z[0];ret+=z[1];}else quality+=z[0];
                    totals.append(k).append('\t').append(z[0]).append('\t').append(z[1]).append('\n');
                }
                String digest=sha(totals.toString().getBytes("UTF-8"));long valid=data.get("Q|valid")[0];
                if(dep!=valid||ret!=valid||quality!=raw||!digest.equals(proofs.getOrDefault(count,digest)))throw new IOException("Invalid totals");
                if(count==42&&!digest.equals("a1aa9c59bcd30733eb5f122e5d9b17cf511c10228db605aaae967d7005e18527"))throw new IOException("Does not match PairBench");
                proofs.put(count,digest);
                String row=id+","+sc.sc().version()+","+cfg.get("spark.executor.instances","auto")+","+cfg.get("spark.executor.cores","auto")+","+r+","+count+","+String.format(Locale.ROOT,"%.4f",seconds)+","+raw+","+valid+","+data.size()+","+digest+","+stats;
                out.append(row).append('\n');System.out.println("BF_DATA "+row);
            }
            if(root.startsWith("oss://")){
                Path p=new Path(file);try(OutputStream dest=p.getFileSystem(sc.hadoopConfiguration()).create(p,false)){
                    dest.write(out.toString().getBytes("UTF-8"));
                }
            }else java.nio.file.Files.write(java.nio.file.Paths.get(file),out.toString().getBytes("UTF-8"));
            System.out.println("BF_DONE "+id+" elapsed="+(System.nanoTime()-begin)/1e9);
        }
    }
}
