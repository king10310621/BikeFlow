import org.apache.hadoop.io.Text;
import org.apache.hadoop.conf.Configuration;
import java.nio.file.*;
import java.util.*;
public class Replay {
    public static void main(String[] args)throws Exception{
        List<String> rows=Files.readAllLines(Paths.get(args[0]));
        for(int count:new int[]{2,4,6,8,10,16}){
            for(String method:new String[]{"hash","fixed","fixedLPT","quad"}){
                Configuration conf=new Configuration(false);
                if(!method.equals("hash"))conf.set("bikeflow.route.file",Paths.get(args[1],method+"-"+count+".tsv").toString());
                BikeJob.StationPartition p=new BikeJob.StationPartition();
                p.setConf(conf);
                long[] actual=new long[count];
                for(String line:rows){
                    String[] r=line.split("\t");
                    int j=p.getPartition(new Text("S|"+r[0]+"|2023-11-01|7"),null,count);
                    for(String other:new String[]{"N|"+r[0]+"|name","L|"+r[0]+"|2023-11-09","S|"+r[0]+"|2023-12-31|17"}){
                        if(p.getPartition(new Text(other),null,count)!=j)throw new AssertionError();
                    }
                    actual[j]+=Long.parseLong(r[1]);
                }
                System.out.println(count+"\t"+method+"\t"+Arrays.toString(actual));
            }
        }
    }
}
