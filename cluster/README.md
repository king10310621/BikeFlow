# 学校 YARN 集群扩展方案

已完成的阿里云 Spark 实验见 [EMR 记录](../emr/README.md)。本目录另存学校集群方案，不计入本次云端测量。

本地已完成 Java 映射对账、真实 Hadoop Partitioner 类回放和 Spark local[3] 训练。学校 HDFS、YARN 多主机、实际 Shuffle 时间与加速比尚未实测。以下为待验证的操作说明。运行前按学校给出的计算主机、队列、存储路径和配额调整参数，不在登录节点直接跑负载。

## 1. 预检

在项目根目录下操作。推荐 JDK 17 和 Spark 3.5.1。Hadoop API 以学校版本为准，预编译 JAR 使用 Spark 3.5.1 捆绑的 Hadoop 3.3.4 API。若需重编译，以学校安装路径配置 SPARK_HOME。

```bash
java -version
hadoop version
hdfs getconf -confKey fs.defaultFS
yarn node -list
spark-submit --version
mkdir -p build
javac -encoding UTF-8 -source 8 -target 8 -cp "$(hadoop classpath):$SPARK_HOME/jars/*" -d build src/*.java
jar cf bikeflow.jar -C build .
java -cp "bikeflow.jar:$SPARK_HOME/jars/*" Replay results/replay.tsv plans
```

## 2. MapReduce 站点路由与性能

bench.py 接受平铺的 CSV 目录，例如单独一份 2023 年 12 月目录。输入需要与训练月份区分，路由效果以 11–12 月为验证集。测试多月时先将不重名 CSV 放入同一新目录。每个任务都使用新的本机和 HDFS 路径，脚本不会删除集群数据。下例中的个人 HDFS 父目录须已存在。

```bash
python3 cluster/bench.py data/csv/12 proof-dec-hash --rounds 3 --reducers 8 --heap 3500m --hdfs "/user/$USER/bf-dec-hash"
python3 cluster/bench.py data/csv/12 proof-dec-grid --rounds 3 --reducers 8 --heap 3500m --strategy fixedLPT --hdfs "/user/$USER/bf-dec-grid"
python3 cluster/bench.py data/csv/12 proof-dec-quad --rounds 3 --reducers 8 --heap 3500m --strategy quad --hdfs "/user/$USER/bf-dec-quad"
```

- --strategy 支持 hash、fixed、fixedLPT、quad。预建的 plans 覆盖 2、4、6、8、10、16 个逻辑分区。路由文件首行标注分区数，后续是站号和分区编号。Job 分发文件，S、L、N 键共用站号映射，未知站点按站号哈希，其他类型按完整键哈希。
- 每轮跑一次 Java 基线和各组开关 Combiner 的 MapReduce 作业，交替先后顺序。输入上传和结果回收、排序、摘要均不计时，作业总耗时包含排队与启动。GNU sort 按 C 字节序排序后再计算 SHA-256，任一组与基线不一致即停止。运行主机须有足够的本地堆和临时磁盘。先以小样本和一轮测试验证环境，再扩大范围。Flow 单机基线使用内存哈希表，不应把全年 40 份 CSV 直接塞入 3.5 GB 堆。
- 每次运行保留 manifest、metrics.csv、每轮日志及结果。记录硬件、JDK、队列等待、并行主机、分片、Map 和 Reduce 任务数、最长任务、Shuffle 字节。排队时长、并发与实际节点用 JobHistory 核对。程序内的 hosts 是曾运行成功任务的主机并集，不能证明同时占用相应物理节点。
- 同一规模的墙钟时间中位数计算 S = T单机 / T集群。只有节点数可控且同构时计算 E = S / N。必须说明输入是在本地盘或 HDFS。若需隔离硬件差异，再安排同配置单节点与多节点 YARN 作业。不要以分区数或本地检索倍数替代集群提速。

## 3. Spark MLlib

先运行 reproduce.py 生成 data/train、data/holdout。训练文件首列是净流量，留出文件首列只有行号，特征列顺序见 scores.json。把这两个目录复制到集群工作目录。使用 Spark client 或 cluster 模式按学校规范调整。使用无尾斜线的完整 HDFS URI，以下仅适用于 hdfs:// 默认文件系统。

```bash
FS=$(hdfs getconf -confKey fs.defaultFS)
BASE="/user/$USER/bf-forecast-01"
hdfs dfs -mkdir "$BASE"
hdfs dfs -put data/train data/holdout "$BASE/"
spark-submit --class Forecast --master yarn --deploy-mode client bikeflow.jar "$FS$BASE/train" "$FS$BASE/holdout" "$FS$BASE/predictions" 24
hdfs dfs -cat "$BASE/predictions/part-*" > spark-cluster.csv
```

回收后按第一列排序，与 results/spark.csv 对齐。Spark 3.5.1 中采样、分片顺序和浮点归约都可能影响树分裂，应验证样本数、行号、误差与运行时长。不能直接套用本机的模型误差。保留本地结果，另建目录重新运行 forecast.py 与 dispatch.py。
