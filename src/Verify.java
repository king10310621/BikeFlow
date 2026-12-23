import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Stream;
// Independent Java event replay for the annual SQL pipeline, memory bounded by station-day.
public class Verify{
 public static void main(String[] args)throws Exception{
    long begin=System.nanoTime();
    Map<String,long[]> values=new TreeMap<>();
    Flow.Sink sink=(key,a,b)->{
        if(key.startsWith("S|")){
            int i=key.lastIndexOf('|');
            int hour=Integer.parseInt(key.substring(i+1));
            key=key.substring(0,i+1)+Flow.band(hour);
        }else if(!key.startsWith("Q|"))return;
        long[] v=values.computeIfAbsent(key,k->new long[2]);v[0]+=a;v[1]+=b;
    };
    try(Stream<Path> files=Files.walk(Paths.get(args[0]))){
        for(Path p:(Iterable<Path>)files.filter(x->x.toString().endsWith(".csv")).sorted()::iterator){
            try(BufferedReader in=Files.newBufferedReader(p)){
                String row;while((row=in.readLine())!=null) Flow.map(row,sink);
            }
            System.out.println(p.getFileName()+" "+values.get("Q|valid")[0]);
        }
    }
    try(BufferedWriter w=Files.newBufferedWriter(Paths.get(args[1]))){
        for(Map.Entry<String,long[]> e:values.entrySet()){
            long[] v=e.getValue();
            w.write(e.getKey()+"\t"+v[0]+"\t"+v[1]+"\n");
        }
    }
    System.out.println("elapsed_ms="+(System.nanoTime()-begin)/1000000);
 }
}
