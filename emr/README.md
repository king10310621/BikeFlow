# 12 月站点分时聚合的 Spark 实测

从项目根目录执行 `python -B verify_results.py` 即可离线复核。原始骑行数据、云账号、网络和 Spark 均不参与这一步。六个应用各有一次预热与九次正式运行。统计取同一应用内三次重复，不能视为独立的集群冷启动实验。

## 从云端回收的记录

下表时间来自控制台的提交时间和同名 OSS 对象最后修改时间，均为北京时间 2026 年 12 月 22 日。两者之差包含调度、启动、预热、九次计算、校验和写出，并非单次运行耗时或平台计费时长。控制台的示例应用未纳入实验。另一次 4 执行器请求未获平台接受，无任务编号，无数据。

| JAR 作业 BikeFlow_PeakBench | 开发队列上限 | 提交 | CSV 出现 | 整月参与 Map 的执行器 |
|---|---:|---|---|---:|
| jr-0d2419217e54829b | 6 CU | 02:25:38 | 02:28:01 | 1 |
| jr-d980b484adc7b203 | 26 CU | 02:29:01 | 02:30:48 | 7 |

两次均在杭州 EMR Serverless Spark 的 dev_queue 提交，使用 esr-4.12.0、Spark 3.5.2、Scala 2.12、CPU 队列，关闭动态分配及 Fusion。工作空间总上限 32 CU。两次均申请 8 个执行器，每个 2 核 8 GB，Driver 2 核 8 GB。开发队列配额调整发生在两次运行之间。无法依据申请数量推断实际并行度。云端两份 CSV 按对象原名归档在 evidence 目录。浏览器识别为 text/plain，保存后恢复 .csv 扩展名，文件内容未编辑。

- 本机 Windows 11、i7-14650HX、16 GB、JDK 17、Spark 3.5.1，堆上限 2000 MB。evidence/localN.csv 为 local[N] 的原文件，按线程数重命名。2 和 8 线程组在云端实验前测量，14 和 24 线程组在实验后补测。共用同一份 JAR，时间不同，不能排除机器负载变化。
- 每个输入任务读一个 gzip 成员，检查摘要和行数。Flow.map 生成的记录中，保留 Q 质量键和 S 站点分时键，片内先合并，再用 reduceByKey 按键相加。8 个归约分区固定，和空间策略实验分开。该方法只将 42 个索引条目分发到执行器，在数据所在端读取字节。
- `round=0` 只作预热。seconds 从构造 RDD 到 collectAsMap 返回，含输入读取与校验，排除上下文初始化、结果校验与写回。executors、hosts 只统计成功的 Map 任务。overlap_ms 取不同 host 的两个任务调度区间的最大交集，peak_tasks 是区间峰值，可能超过并行槽位数。map_p50_ms 取排序后下标 n//2 的耗时。retries 实际为监听器观察到的非成功任务结束事件数。task_ms、gc_ms 按任务累加，不能当墙钟时间。
- 云端中样本第三轮有 8 个执行器，耗时 6.6141 秒。三轮全部纳入计算。summary.json 的 speedup 为各组中位数除以并行组中位数，mean_ratio 及 range 以 24 线程为基准，后者是九种两两比较的包络，不能解读为置信区间。
- `reference/keys-*.tsv` 为 Python 独立计算的文本。SHA-256 对键排序后的 UTF-8 内容计算，每行格式为键、制表符、计数一、制表符、计数二、LF。S 对应借出、归还。Q|valid 对应有效笔数与总时长毫秒，其他 Q 对应首个拒绝原因的行数与零。全月输出摘要为 `a1aa9c59bcd30733eb5f122e5d9b17cf511c10228db605aaae967d7005e18527`。

## 重建输入并在本机重跑

在项目根目录执行以下 PowerShell 命令。将 `SPARK_HOME` 设为本机 Spark 3.5.1 安装目录，将示例中的 `../csv/12` 换成实际 CSV 目录。先取得年包中 202312 的原始 CSV，保持文件名、字节与换行。选择尚不存在的输出目录。参考环境为 Python 3.13。不同 zlib 版本可能造成压缩字节不同，pack.py 会将更新的索引嵌入新副本，原文件不变。reference.py 严格要求本次原始字节摘要。

```powershell
python emr/prepare.py ../csv/12 ../replay-parts
python emr/pack.py ../replay-parts ../replay-data
python emr/reference.py ../replay-data/december.bin ../replay-keys
python emr/local.py $env:SPARK_HOME/jars ../replay-data 24
```

可将 24 换为 2、8、14。原始数据与 jars 目录需要按机器实际位置调整。每次生成 bf-local-*.csv。归档的程序摘要为 `5cc76d382cfbc043e1b78ff544cee3a7d11854fcc470bd0abee0139552f12687`，december.bin 文件为 120873757 字节，摘要为 `da02cbae5549c55661ff16b01affd5161243f57d3410d773f975549536071d9a`。公开版移除默认 OSS 地址后重新编译，校验脚本检查公开版 JAR 的 SHA-256 `804baec3a2f3e726451b91473f099013f9d884d5f6ab632121a144d9b62600ea`，以及原始分片索引和实测 CSV。计时结果来自原实验，未用公开版重新计时。若需重新编译，建议在新目录保存副本，JAR 时间戳会改变摘要。

```powershell
javac -encoding UTF-8 --release 8 -cp "$env:SPARK_HOME/jars/*" -d ../replay-classes src/Flow.java emr/PeakCloud.java
jar cf ../recompiled.jar -C ../replay-classes . -C emr blocks.tsv
```

## 云端配置记录

复核已有结果不需要重新开通云服务。本次计算额度未覆盖工作空间的管控服务费。工作空间即使没有活跃作业也可能产生费用。再次部署前应先确认计算、管控、对象存储与传输费用。项目中没有自动提交、自动恢复或定时任务。

在已获授权的工作空间中使用 Spark JAR 批任务。将 pack.py 产生的两个文件置于同一私有 OSS 前缀下，选择该 JAR，入口类 PeakCloud。程序第一个参数应为本人有读写权限的 oss://桶名/前缀，末尾不加斜杠。公开版已移除原实验的默认桶地址，必须显式传入自己的路径。程序创建 bf-应用编号.csv 并输出 BF_DATA 行。不要在代码或参数里填写账号口令。

使用 `python -B emr/analyze.py` 从归档重新生成 summary.json，再用 `python -B build.py` 重建离线页面。报告中的解释针对本次测量，替换数据后需同步复核文字和表格。
