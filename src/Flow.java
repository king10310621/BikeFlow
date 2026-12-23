import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.time.*;
import java.util.*;
import java.util.regex.Pattern;

/** Shared single-pass mapper. Values are integer pairs, so partial sums are exact. */
public final class Flow {
    interface Sink { void put(String key,long a,long b) throws IOException,InterruptedException; }
    static final Pattern ID=Pattern.compile("[A-Za-z0-9._-]+");
    static String[] csv(String s) {
        if(s.indexOf('"')<0) return s.split(",",-1);
        List<String> cols=new ArrayList<>();
        StringBuilder field=new StringBuilder();
        boolean quoted=false;
        for(int i=0;i<s.length();i++){
            char c=s.charAt(i);
            if(c=='"'){
                if(quoted && i+1<s.length() && s.charAt(i+1)=='"'){field.append(c);i++;}
                else quoted=!quoted;
            }else if(c==',' && !quoted){cols.add(field.toString());field.setLength(0);}
            else field.append(c);
        }
        if(quoted) return new String[0];
        cols.add(field.toString());
        return cols.toArray(new String[0]);
    }
    static String band(int h){return h>=7&&h<9?"AM":h>=17&&h<19?"PM":"REST";}
    static String kind(LocalDateTime t){return t.getDayOfWeek().getValue()<6?"W":"E";}
    static void station(Sink out,String id,String name,double lat,double lon,LocalDateTime t,boolean dep)
        throws IOException,InterruptedException {
        long a=dep?1:0,b=1-a;
        String h=t.toLocalDate()+"|"+t.getHour();
        out.put("S|"+id+"|"+h,a,b);
        // Fixed grid, 500 m near 40.75N. Floor keeps negative cells distinct.
        int x=(int)Math.floor((lon+74)*168.6),y=(int)Math.floor((lat-40.75)*222.4);
        out.put("G|"+kind(t)+"|"+band(t.getHour())+"|"+x+"|"+y,a,b);
        out.put("L|"+id+"|"+t.toLocalDate(),Math.round(lat*1e6),Math.round(lon*1e6));
        out.put("N|"+id+"|"+name.replaceAll("[\\p{Cntrl}|]"," ").trim(),1,0);
    }
    static void map(String line,Sink out) throws IOException,InterruptedException {
        if(line.startsWith("\uFEFF")) line=line.substring(1);
        if(line.startsWith("ride_id,") || line.startsWith("\"ride_id\","))return;
        String[] v=csv(line);
        if(v.length!=13||v[0].trim().isEmpty()){out.put("Q|format",1,0);return;}
        if(!ID.matcher(v[5]).matches()||!ID.matcher(v[7]).matches()){
            out.put("Q|station",1,0);return;
        }
        LocalDateTime t,u;
        try{t=LocalDateTime.parse(v[2].replace(' ','T'));u=LocalDateTime.parse(v[3].replace(' ','T'));}
        catch(DateTimeException e){out.put("Q|time",1,0);return;}
        long ms=Duration.between(t,u).toMillis();
        if(ms<60000||ms>7200000){out.put("Q|duration",1,0);return;}
        double x,y,z,w;
        try{x=Double.parseDouble(v[8]);y=Double.parseDouble(v[9]);z=Double.parseDouble(v[10]);w=Double.parseDouble(v[11]);}
        catch(NumberFormatException e){out.put("Q|geo",1,0);return;}
        if(!(x>40.45&&x<40.95&&z>40.45&&z<40.95&&y> -74.3&&y< -73.65&&w> -74.3&&w< -73.65)){
            out.put("Q|geo",1,0);return;
        }
        String user=v[12].trim();
        if(!user.equals("member")&&!user.equals("casual")){out.put("Q|user",1,0);return;}
        out.put("Q|valid",1,ms);
        out.put("T|"+t.toLocalDate()+"|"+t.getHour()+"|"+user,1,ms);
        out.put("O|"+kind(t)+"|"+band(t.getHour())+"|"+v[5]+"|"+v[7],1,0);
        station(out,v[5],v[4],x,y,t,true);
        station(out,v[7],v[6],z,w,u,false);
    }
    // Standalone single JVM reference, no Hadoop jars required.
    public static void main(String[] args)throws Exception{
        if(args.length!=2)throw new IllegalArgumentException("Flow csv_dir new_output.tsv");
        long start=System.nanoTime();
        Map<String,long[]> totals=new HashMap<>();
        Sink add=(k,a,b)->{long[] n=totals.computeIfAbsent(k,key->new long[2]);n[0]+=a;n[1]+=b;};
        File[] files=new File(args[0]).listFiles((d,n)->n.endsWith(".csv")&&!n.startsWith("."));
        if(files==null||files.length==0)throw new IOException("No CSV files");
        for(File f:files)try(BufferedReader in=Files.newBufferedReader(f.toPath(),StandardCharsets.UTF_8)){
            String line;
            while((line=in.readLine())!=null)map(line,add);
        }
        if(!totals.containsKey("Q|valid"))throw new IOException("No valid rides. Check CSV schema.");
        try(BufferedWriter w=Files.newBufferedWriter(Paths.get(args[1]),StandardCharsets.UTF_8,StandardOpenOption.CREATE_NEW)){
            for(Map.Entry<String,long[]> e:totals.entrySet()){
                long[] n=e.getValue();
                w.write(e.getKey()+"\t"+n[0]+","+n[1]+"\n");
            }
        }
        System.out.printf(Locale.ROOT,"valid=%d keys=%d seconds=%.3f%n",totals.get("Q|valid")[0],totals.size(),(System.nanoTime()-start)/1e9);
    }
}
