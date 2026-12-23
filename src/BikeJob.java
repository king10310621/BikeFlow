import java.io.IOException;
import org.apache.hadoop.conf.*;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.*;
import org.apache.hadoop.mapreduce.*;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.util.*;

public class BikeJob extends Configured implements Tool {
    public static class MapRide extends Mapper<LongWritable,Text,Text,Text>{
        protected void setup(Context ctx)throws IOException{
            ctx.getCounter("MapHosts",java.net.InetAddress.getLocalHost().getHostName()).increment(1);
        }
        public void map(LongWritable pos,Text line,Context ctx)throws IOException,InterruptedException{
            Flow.map(line.toString(),(key,a,b)->{
                if(key.startsWith("Q|"))ctx.getCounter("BikeFlow",key.substring(2)).increment(a);
                ctx.write(new Text(key),new Text(a+","+b));
            });
        }
    }
    public static class Sum extends Reducer<Text,Text,Text,Text>{
        public void reduce(Text key,Iterable<Text> values,Context ctx)throws IOException,InterruptedException{
            long a=0,b=0;
            for(Text v:values){
                String s=v.toString(); int i=s.indexOf(',');
                a+=Long.parseLong(s.substring(0,i)); b+=Long.parseLong(s.substring(i+1));
            }
            ctx.write(key,new Text(a+","+b));
        }
    }
    public static class FinalSum extends Sum{
        protected void setup(Context ctx)throws IOException{
            ctx.getCounter("ReduceHosts",java.net.InetAddress.getLocalHost().getHostName()).increment(1);
        }
    }
    public static class StationPartition extends Partitioner<Text,Text> implements Configurable{
        private Configuration conf;
        private int expected;
        private final java.util.Map<String,Integer> route=new java.util.HashMap<>();
        public Configuration getConf(){return conf;}
        public void setConf(Configuration cfg){
            conf=cfg;
            String plan=cfg.get("bikeflow.route.file");
            if(plan==null)return;
            try(java.io.BufferedReader reader=java.nio.file.Files.newBufferedReader(java.nio.file.Paths.get(plan))){
                expected=Integer.parseInt(reader.readLine());
                if(expected<1)throw new IllegalArgumentException("Bad partition count");
                String line;
                while((line=reader.readLine())!=null){
                    String[] p=line.split("\t");
                    int n=Integer.parseInt(p[1]);
                    if(n<0||n>=expected||route.put(p[0],n)!=null)throw new IllegalArgumentException("Bad routing row");
                }
            }catch(IOException e){throw new IllegalStateException(e);}
        }
        public int getPartition(Text key,Text value,int count){
            if(expected!=0&&expected!=count)throw new IllegalArgumentException("Plan does not match reducers");
            String s=key.toString();
            if("SLN".indexOf(s.charAt(0))>=0){
                int end=s.indexOf('|',2);
                s=end<0?s.substring(2):s.substring(2,end);
                Integer partition=route.get(s);
                if(partition!=null)return partition;
            }
            return (s.hashCode()&Integer.MAX_VALUE)%count;
        }
    }
    public int run(String[] args)throws Exception{
        if(args.length!=4)throw new IllegalArgumentException("input output reducers on|off");
        int n=Integer.parseInt(args[2]);
        if(n<1||!args[3].matches("on|off"))throw new IllegalArgumentException("reducers >= 1, combiner on|off");
        Job j=Job.getInstance(getConf(),"BikeFlow-r"+n+"-"+args[3]);
        String uri=getConf().get("bikeflow.plan");
        if(uri!=null){
            j.addCacheFile(java.net.URI.create(uri+"#bf-route.tsv"));
            j.getConfiguration().set("bikeflow.route.file","bf-route.tsv");
        }
        j.setJarByClass(BikeJob.class);
        j.setMapperClass(MapRide.class);
        if("on".equals(args[3]))j.setCombinerClass(Sum.class);
        j.setPartitionerClass(StationPartition.class);
        j.setReducerClass(FinalSum.class);
        j.setNumReduceTasks(n);
        j.setOutputKeyClass(Text.class);j.setOutputValueClass(Text.class);
        FileInputFormat.addInputPath(j,new Path(args[0]));
        FileOutputFormat.setOutputPath(j,new Path(args[1]));
        long start=System.nanoTime();
        if(!j.waitForCompletion(true))return 1;
        Counters c=j.getCounters();
        java.util.Set<String> workers=new java.util.TreeSet<>();
        for(String type:new String[]{"MapHosts","ReduceHosts"})
            for(Counter host:c.getGroup(type))if(host.getValue()>0)workers.add(host.getName());
        System.out.println("METRIC\t"+j.getJobID()+"\t"+n+"\t"+args[3]+"\t"+
            (System.nanoTime()-start)/1000000+"\t"+c.findCounter("BikeFlow","valid").getValue()+"\t"+
            c.findCounter(TaskCounter.MAP_OUTPUT_RECORDS).getValue()+"\t"+
            c.findCounter(TaskCounter.COMBINE_OUTPUT_RECORDS).getValue()+"\t"+
            c.findCounter(TaskCounter.REDUCE_SHUFFLE_BYTES).getValue()+"\t"+
            c.findCounter(TaskCounter.REDUCE_OUTPUT_RECORDS).getValue()+"\t"+workers.size()+"\t"+String.join(",",workers));
        return c.findCounter("BikeFlow","valid").getValue()>0?0:2;
    }
    public static void main(String[] a)throws Exception{System.exit(ToolRunner.run(new BikeJob(),a));}
}
