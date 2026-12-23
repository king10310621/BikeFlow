# BikeFlow · 纽约共享单车需求预测与调度优化

基于 2023 年纽约 Citi Bike 的 3,490 万笔有效骑行记录，分析早晚高峰的车辆流动，预测各站点的借还需求，并评估不同调运方案和 Spark 集群的计算性能。

**[在线打开可视化看板](https://king10310621.github.io/BikeFlow/)**　·　**[下载完整项目 ZIP](https://github.com/king10310621/BikeFlow/archive/refs/heads/main.zip)**　·　[阅读实验报告](BikeFlow-report.pdf)　·　[查看实验记录](emr/README.md)　·　[答辩讲稿与问答](答辩讲稿与问答.md)

## 在线体验

直接打开 [BikeFlow 看板](https://king10310621.github.io/BikeFlow/)，无需登录。点击右上角“答辩演示”，可按步骤查看站点潮汐、预测与调度、节假日反例和 Spark 实测结果。首次访问需要加载约 4.9 MB 的页面，之后切换参数无需连接云端计算服务。

## 离线体验

1. 下载 ZIP 并完整解压，进入 `BikeFlow-main` 文件夹。
2. 双击 `BikeFlow.html`，用 Edge 或 Chrome 打开。看板内置数据，可以离线浏览，无需安装 Python、Java 或登录云平台。
3. 点击右上角“答辩演示”，用左右方向键切换八个步骤，按 Esc 退出。切换参数会读取已计算的方案。

如需修改代码，也可以使用 Git 克隆仓库。

```bash
git clone https://github.com/king10310621/BikeFlow.git
cd BikeFlow
```

## 实验范围

分析覆盖 2023 年全年。第 8 至 9 页展示配对比较与站点影响。第 10 至 12 页展示同一 JAR 在 4 档单机和两组云端环境下的计时及异常分析。单机 24 线程整月中位用时 2.6628 秒，云端为 1.8730 秒。加速比为 1.42，结论限于预热后的 12 月站点分时聚合。原始骑行明细和 Spark 依赖不随仓库分发。离线验证可直接使用已有结果。

## 一条可以现场演示的路线

1. **潮汐地图**。搜索 5470.12 并选中 North Moore St & Greenwich St。工作日早峰净流入 14,156 辆次，晚峰净流出 16,625 辆次。切换网格和热门流向看借还密度与实际起终点。聚类页比较不同 K，标签只代表骑行行为。
2. **分区实验**。切到 8 个分区，点右侧某个分区看它的四叉树叶区。比较四种策略。再切到 16。固定网格加 LPT 在这个任务上最均衡，四叉树也优于简单哈希。不能据此宣布集群加速。
3. **需求预测**。看同一站的测试周曲线，比较完整模型、Spark 模型和历史均值。界面提供 60 个测试期净流量绝对值较大的站点作为案例，误差表覆盖所有 1,821 个预测站点。点击“看调度回测”。
4. **调度回测**。选 12-01 早峰、每峰 200 辆、完整模型 λ=0.6。右侧向下滚动，点击线路放大。切到 12-25 早峰，展示失衡加重的反例。讨论假日与库存不足可能造成的偏差。
5. **成本收益**。同预算下对照就近优先、历史均值、Spark 和六档距离惩罚。绿色连线表示九个候选方案中的非支配点。参数是离散的，选项与各点一一对应。点击“查看所选线路”返回当日方案。λ=0.6 是演示设定，未从测试月搜索最佳值。

6. **集群实测**。先比较整月和小样本，再把中样本切到均值。查看第 3 轮最慢 Map 的时长。更改单机线程数，解释为何主报告用 24 线程作对照。

7. **站点影响**。默认显示 12 月 25 日早峰。日历正数表示相对所选对照的改善量。右侧站点明细始终对比不调度。点击站名可定位一条相关线路，点“查看本峰站点影响”可返回。

## 证据在哪里

| 位置 | 内容 |
|---|---|
| results/source.json、audit.json、java.txt | 年包和 40 个 CSV 的 SHA-256、分月清洗、ID 查重、Java 对账 |
| results/annual.json、cube.npz | 全年汇总和站点日级借还、两峰数组，含 2,354 个站号 |
| results/spatial.json、partition-check.tsv、plans/ | 六档分区数、24 组负载、检索原始时间、18 份非哈希路由表 |
| results/weather.json、scores.csv、scores.json | 8,760 条小时天气，模型对照、消融、逐日 MAE 和区间 |
| results/spark.txt、spark.csv | 本地 Spark 的样本数、迭代训练用时与逐样本预测。第二列为预测，第一列是留出集行号 |
| results/forecast.csv | 12 月 76,482 行逐站实际值、三种预测及假设的库存和容量 |
| results/dispatch.csv、dispatch.json、policy.json | 1,134 个高峰情景、每条线路、累计结果 |
| emr/evidence、emr/reference、emr/summary.json | 原始 Spark 计时 CSV、独立 Python 参考结果、汇总统计与实际并行记录 |
| results/impact.json、station-impact.csv | 距离权重 0.6 的 3 种预算、126 个高峰情景、15 组配对分析与逐站累计净改善 |

运行 `python -B impact.py` 可重算站点影响。CSV 中 active_baseline 与 active_residual 只统计站点被调运的高峰，其他峰未改变，故 net_gain 也等于该站全月净改善。bikes_handled 对调出和调入各计一次。对站号按文本导入，先筛选 budget=200，再按 net_gain 升序查看加重站点。配对样本按日抽取，种子 42，5,000 次排序后的第 125 和 4,875 个均值给出区间端点。

**只核对结果**，Python 3.11 以上即可，无需另装依赖。

```powershell
python verify_results.py
```

核验程序独立读取交付文件，检查三种预测的 MAE、所有调度方案的容量与守恒、线路距离、逐站失衡变化以及分区总量。dispatch.json 的线路为 [调出站索引, 调入站索引, 辆数, 米]，索引指向 annual.json 的 station 数组。policy.json 的值为 [累计降幅百分数, 每峰车公里, 每峰调运量, 加重站次, 基准失衡, 方案失衡]。预测表的站号应按文本读取，避免电子表格软件删掉末尾零。

## 重算与训练

在项目根目录执行。推荐 Python 3.13，JDK 17。演示与核对结果不需要 Spark。脚本将结果写入项目之外的新目录，保留原始版本。避免使用已存在的输出目录。数值库、树算法、任务调度与硬件不同可能产生小差异。

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python reproduce.py ..\recomputed
```

默认读取随包附带的站点汇总和 Spark 预测。重新计算空间分区、特征、随机森林、梯度提升、消融、调度和网页。参考报告与原始核对凭证仍是首次实测记录。report.py 使用微软雅黑和本次实测文字编排 PDF。如重新计时或改动参数，先核对表格与文字再执行。看板、报告和示例数据固定使用 2023 年口径。

**重新训练 Spark** 可追加 `--jars <Spark 3.5.1 的 jars 文件夹>`。请指定本机 Spark 安装目录下的 `jars` 子目录。已编译的 bikeflow.jar 包含 Java 8 字节码，运行 Spark 仍推荐 Java 17。Spark 库不随包分发。

**从原始 CSV 全量重算** 可同时追加 `--raw <年度ZIP路径> --jars <jars文件夹>`。原始年包的下载链接见下方数据来源。重新解压需额外磁盘。原始明细不在分享包内。ingest.py 处理官网年包中的嵌套月包，annual.py 聚合、查重并写出数组，Verify.java 与 audit.py 逐键复核。需要换版本重编译时可用[集群说明中的命令](cluster/README.md)。

## 输入输出和实验假设

- 全年有效 34,903,859 笔。站号允许英文字母、数字、点、横线与下划线，保留文本。时长取 1 至 120 分钟。CSV 每行一笔，按本地钟表时间处理，夏令时切换附近可能存在时长误差。日类型按周一至五与周末划分，法定假日保留。
- 空间分区以前十个月的权重和代表坐标建表。LPT 按负载从大到小，把下一片区域交给当前最轻的分区。留出期统计的是站点事件条数，网格、OD 等其他键与 Combiner 后的传输成本要另测。四叉树检索实验用每叶 12 个站的阈值，与负载分区树的事件阈值不同。
- 预测模型只使用一季度固定的坐标、K-Means 分组和 6 个近邻。4–10 月训练，11 月选主模型，12 月每日滚动取此前已知历史，不重新拟合。25 项特征的顺序见 scores.json。天气取高峰前两个小时的时间标签和向前三小时累计雨量。ERA5 是事后重建的天气，不能视为当时实时可得的预报。假日为手工标志，未覆盖所有特殊活动。
- sklearn 直方图梯度提升使用 100 轮、学习率 0.08，树叶上限 25。随机森林为 24 棵树，最大深度 15。Spark MLlib GBT 为 24 轮、深度上限 5。三种模型的配置不同，预测差异不能归因于分布式框架。两种去特征实验单独报告。按日配对 Bootstrap 使用种子 42、5,000 次重采样。
- 调运只给出候选站对与数量。模拟容量与一季度活跃度有关，库存取半容量。每峰重置，最多 10 辆/站、2 km/站对。近似距离按每经度 84.3 km、每纬度 111.2 km 计算，不含路网与卡车路径。其他站不调度，仍计入全市净失衡。就近对照使用相同的完整预测与资源约束。
- 各方案同一峰独立对照，假定历史骑行不随调度而改变。测试结果不能证明缺车率、用户等待时间或运营成本的真实变化。12 月 25 日的异常属于事后发现，不据此剔除数据。

## 数据来源

- [Citi Bike System Data](https://citibikenyc.com/system-data) · [2023 原始年包](https://s3.amazonaws.com/tripdata/2023-citibike-tripdata.zip) · [使用条款](https://citibikenyc.com/data-sharing-policy)。本项目为独立课程研究。
- [Open-Meteo 历史天气说明](https://open-meteo.com/en/docs/historical-weather-api) · [本次查询](https://archive-api.open-meteo.com/v1/archive?latitude=40.76&longitude=-73.98&start_date=2023-01-01&end_date=2023-12-31&hourly=temperature_2m,precipitation,wind_speed_10m&timezone=America%2FNew_York&models=era5)。ERA5 经 Open-Meteo 提供，按小时对齐并计算滞后特征，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。
- [纽约市规划局行政区边界](https://data.cityofnewyork.us/City-Government/Borough-Boundaries/gthc-hcne/data)。shore.json 为简化后的外轮廓，仅供示意。
- [EMR 实测与复现](emr/README.md) 记录实际使用的配置、计时边界与复核方法。另附 [YARN 扩展方案](cluster/README.md)。

看板逻辑测试可选用 Node.js 执行 node test_dashboard.js。该程序使用模拟控件检查日历、线路联动和数据展示，不检查浏览器像素布局。
