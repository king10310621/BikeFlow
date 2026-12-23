import java.io.*;
import java.nio.file.*;
import java.util.*;
import org.apache.spark.SparkConf;
import org.apache.spark.api.java.*;
import org.apache.spark.mllib.linalg.Vectors;
import org.apache.spark.mllib.regression.LabeledPoint;
import org.apache.spark.mllib.tree.GradientBoostedTrees;
import org.apache.spark.mllib.tree.configuration.BoostingStrategy;
import org.apache.spark.mllib.tree.model.GradientBoostedTreesModel;

// Input rows: net label (or row index on holdout), comma-separated doubles. No header.
public class Forecast {
    static LabeledPoint parse(String line) {
        String[] f=line.split(",");
        double[] x=new double[f.length-1];
        for(int i=1;i<f.length;i++) x[i-1]=Double.parseDouble(f[i]);
        return new LabeledPoint(Double.parseDouble(f[0]),Vectors.dense(x));
    }
    static JavaRDD<LabeledPoint> input(JavaSparkContext sc,String path)throws Exception{
        if(path.startsWith("hdfs:"))return sc.textFile(path).map(Forecast::parse);
        if(!sc.master().startsWith("local"))throw new IllegalArgumentException("Use hdfs:// paths outside local mode");
        List<String> parts=new ArrayList<>();
        try(DirectoryStream<Path> files=Files.newDirectoryStream(Paths.get(path),"*.csv")){
            for(Path f:files)parts.add(f.toAbsolutePath().toString());
        }
        Collections.sort(parts);
        return sc.parallelize(parts,parts.size()).flatMap(f->Files.readAllLines(Paths.get(f)).iterator()).map(Forecast::parse);
    }
    public static void main(String[] args)throws Exception{
        SparkConf conf=new SparkConf().setAppName("BikeFlow-peak-GBT");
        if(!conf.contains("spark.master"))conf.setMaster("local[3]");
        try(JavaSparkContext sc=new JavaSparkContext(conf)){
            sc.setLogLevel("ERROR");
            JavaRDD<LabeledPoint> train=input(sc,args[0]).cache();
            long count=train.count();
            System.out.println("MASTER="+sc.master()+" N="+count+" partitions="+train.getNumPartitions());
            BoostingStrategy s=BoostingStrategy.defaultParams("Regression");
            s.setNumIterations(Integer.parseInt(args[3]));
            s.getTreeStrategy().setMaxDepth(5);
            s.getTreeStrategy().setMaxBins(32);
            s.getTreeStrategy().setMaxMemoryInMB(128);
            long start=System.nanoTime();
            GradientBoostedTreesModel m=GradientBoostedTrees.train(train,s);
            System.out.println("train_ms="+(System.nanoTime()-start)/1000000);
            train.unpersist();
            JavaRDD<String> preds=input(sc,args[1]).map(p->(int)p.label()+","+m.predict(p.features()));
            if(args[2].startsWith("hdfs:"))preds.saveAsTextFile(args[2]);
            else Files.write(Paths.get(args[2]),preds.collect());
        }
    }
}
