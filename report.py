"""Rebuild the 2023 project report from the verified reference run."""
from pathlib import Path
import json,os,re
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor as hexcol
from reportlab.lib.pagesizes import A4
root=Path(__file__).resolve().parent
d=json.loads((root/'results/annual.json').read_text(encoding='utf8'))
assert d['quality']['valid']==34903859
for font,filename in [('R','msyh.ttc'),('B','msyhbd.ttc')]:
    pdfmetrics.registerFont(TTFont(font,str(Path(os.getenv('FONTDIR','C:/Windows/Fonts'))/filename)))
W,H=A4
c=canvas.Canvas(str(root/'BikeFlow-report.pdf'),pagesize=A4)
c.setTitle('BikeFlow | 纽约共享单车潮汐与调度回测')
navy='#123345';teal='#007b70';muted='#526b7a';blue='#2476bb';red='#d65339';pale='#ecf4f5'
def box(x,y,w,h,col):
    c.setFillColor(hexcol(col));c.rect(x,H-y-h,w,h,stroke=0,fill=1)
def txt(x,y,s,size=10,col=navy,b=False,right=False):
    s=str(s);font='B' if b else 'R'
    c.setFont(font,size);c.setFillColor(hexcol(col))
    if not right and x+pdfmetrics.stringWidth(s,font,size)>W-30:print('overflow',s)
    (c.drawRightString if right else c.drawString)(x,H-y,s)
def para(y,s,w=498,x=48,size=10.6,leading=18,col=navy):
    line=''
    for char in re.findall(r'[a-zA-Z0-9]+(?:[.,/–-][a-zA-Z0-9]+)*[%]?|.',s):
        if pdfmetrics.stringWidth(line+char,'R',size)>w and char not in '，。、“”）':
            txt(x,y,line,size,col);y+=leading;line=''
        line+=char
    txt(x,y,line,size,col)
    return y+leading
def head(n,tag,title):
    c.bookmarkPage('p'+str(n));c.addOutlineEntry(tag+'   '+title,'p'+str(n))
    box(0,0,W,6,teal);txt(48,44,'BikeFlow    /    大数据管理与分析',10,teal,True);txt(547,44,tag,9,muted,True,True)
    box(48,57,499,1,'#ccdce0');txt(48,98,title,21,navy,True)
    box(48,791,499,1,'#ccdce0');txt(48,812,'纽约 Citi Bike    /    2023 年度归档    ·    单机与云端实测',8.5,muted);txt(547,812,f'{n:02d}    /    13',9,teal,True,True)
def section(y,s):txt(48,y,s,13,teal,True)
def note(y,s,h=60):
    box(48,y,499,h,pale);box(48,y,3,h,teal);last=para(y+20,s,468,62,10,16)
    if last>y+h+10:print('long note',s)
def table(y,widths,rows,h=27):
    for r,row in enumerate(rows):
        x=48
        box(x,y,sum(widths),h,navy if not r else '#edf4f6' if r%2 else '#f8fafb')
        for j,(v,w) in enumerate(zip(row,widths)):
            size=9.3
            while pdfmetrics.stringWidth(str(v),'B' if not r else 'R',size)>w-14:size-=.25
            txt(x+8 if j==0 else x+w-8,y+h*.63,v,size,'#ffffff' if not r else navy,r==0,j>0)
            x+=w
        y+=h
    return y
def page():c.showPage()
def map_panel(x,y,slot,title):
    w=243;h=240
    box(x,y,w,h,'#d9e8ee')
    c.saveState()
    q=c.beginPath();q.rect(x,H-y-h,w,h);c.clipPath(q,stroke=0)
    def pt(a,b):return x+121+(a-2.5)*13,H-y-118+(b+.4)*13
    c.setFillColor(hexcol('#fcfbf6'))
    for ring in json.loads((root/'shore.json').read_text()):
        p=c.beginPath();p.moveTo(*pt(*ring[0]))
        for v in ring[1:]:p.lineTo(*pt(*v))
        p.close();c.drawPath(p,stroke=0,fill=1)
    pts=[]
    for s in d['station']:
        f=sum(b-a for a,b in s[4][slot:slot+2]);pts.append((abs(f),f,s[2],s[3]))
    c.setFillAlpha(.82)
    for mag,f,a,b in sorted(pts):
        if mag<150:continue
        c.setFillColor(hexcol(blue if f>0 else red));c.circle(*pt(a,b),min(4.8,mag**.5*.054+.45),stroke=0,fill=1)
    c.restoreState();txt(x,y+h+18,title,10,navy,True)

def get(name):return json.loads((root/'results'/f'{name}.json').read_text(encoding='utf8'))
sp=get('spatial');scores=get('scores');pol=get('policy');source=get('source')
def line(x,y,a,b,color=muted,w=1):
    c.setStrokeColor(hexcol(color));c.setLineWidth(w);c.line(x,H-y,a,H-b)
head(1,'01    研究摘要','纽约共享单车的潮汐、预测与调度')
txt(48,126,'全年分区、预测与调度回测    /    Spark 站点聚合的云端验证',13,muted)
for x,t,v in [(48,'有效骑行记录','34,903,859'),(224,'纳入预测的站点','1,821'),(394,'模拟失衡降幅','4.23%')]:
    txt(x,175,v,22,teal,True);txt(x,195,t,9.5,muted)
para(225,'同样的运力，按预测调车比就近调车能多抵消多少失衡？网格按负载分配时最均衡。完整模型较 20 日均值降低 13.82% 的预测误差。12 月分时聚合预热后，云端较单机 24 线程节省 29.7% 的时间。')
map_panel(48,286,7,'周一至周五早峰   07:00–09:00')
map_panel(304,286,17,'周一至周五晚峰   17:00–19:00')
txt(48,571,'图 1   纽约中心区。蓝色为净流入，橙色为净流出。点越大，失衡越强。略去绝对值小于 150 的站点。',8.6,muted)
section(610,'一处站点的反转，为什么需要分时决策')
para(638,'North Moore St & Greenwich St 在工作日早峰累计净流入 14,156 辆次，晚峰却净流出 16,625 辆次。两峰合并后只见净流出 2,469 辆次。按全日总量分配车辆，很容易错过早晚不同的调度方向。')
note(695,'12 月主情景每峰最多调运 200 辆。取距离权重 0.6 时，累计失衡减少 10,350 辆次，较就近策略多抵消 4,762 辆次，但运输量更大。784 个参与站点中有 141 个累计失衡加重。第 8–9 页分析这一差异，第 10–12 页检验 Spark 加速效果。',73)
page()
head(2,'02    数据工程','两条计算路径如何相互校验')
section(136,'原始数据与质量控制')
para(162,'纽约 2023 年归档含 12 个月、约 6.87 GB 的 CSV。按骑行 ID 分桶查重，未发现重复 ID。先检查站号，再检查起止时间与时长、坐标及会员类别，每行只计第一个失败原因。')
table(207,[152,239,108],[['步骤','口径','记录数'],['原始骑行','三千五百余万笔独立订单','35,106,986'],['站号异常','缺失或含字母、数字、点、横线、下划线以外字符','105,177'],['时长越界','本地钟表时间，保留 1–120 分钟','97,769'],['坐标越界或缺失','纬度 40.45–40.95，经度 −74.30 至 −73.65，开区间','181'],['纳入分析','平均 12.95 分钟，覆盖 2,354 个站号','34,903,859']],24)
section(389,'从订单到站点与区域')
para(416,'DuckDB 按月解析并落盘为 Parquet，分别用借车和还车时刻生成事件。OD 按出发时段聚合，保留同站骑行，总量守恒。站点曲线只取自然年，另有 151 个跨年端点。采用当地时间，夏令时切换附近存在时长误差。')
para(482,'Java 程序独立重读全部 CSV，沿用 Hadoop Mapper 的清洗规则。每个站点按日期拆为早峰、晚峰及其他时段。与 SQL 结果做全外连接，逐键比对借出与归还量。另核对拒绝原因、有效行数及累计骑行毫秒。')
note(545,'1,889,014 个站点、日期与时段组合，差异为 0。Java 独立复核扫描用时 260.35 秒。它只写出对账所需字段，不能作为全量 MapReduce 作业的加速比基准。',60)
section(639,'执行边界')
para(664,'全年汇总、空间分区回放、模型训练与调度在本机完成。云端另取 12 月原始记录，运行同一 Java 清洗逻辑，按站号和高峰时段做分布式聚合。该作业检验了数据处理环节的加速效果。')
para(732,'Hadoop 路由和 YARN 脚本保留为扩展实现。尚未在 YARN 上测量不同分区策略的通信成本。',size=9.8,col=muted)
page()
head(3,'03    自适应空间分区','改善负载的关键是划分，还是分配？')
para(140,'以 1–10 月站点借还事件量作为权重。四叉树从边长 64 km 的正方形开始，区域权重超过总权重除以 32P 时递归四分，直到单站或边长不超过 125 m。P 为逻辑分区数。固定网格边长约 500 m。')
para(202,'在两种空间划分上分别应用最长处理时间优先规则（LPT），将最重的剩余区域放入当前最轻分区。对比站号哈希与网格编号哈希。11–12 月共 9,985,754 次借还，其中未见站点的 33,861 次事件回退到站号哈希。')
section(278,'留出期峰均比 L = 最大分区事件数 / 分区平均事件数')
rows=[['分区数 P','站号哈希','网格哈希','网格 + LPT','四叉树 + LPT']]
for p,t in sp['tests'].items():rows.append([p]+[f"{t[k]['L']:.4f}" for k in ['hash','fixed','fixedLPT','quad']])
table(297,[80,94,92,108,125],rows,24)
a=sp['tests']['8']
txt(48,492,'图 2   8 分区时各分区的事件量，相对均值 100%',10,navy,True)
txt(364,492,'站号哈希',9,blue,True);txt(452,492,'四叉树 + LPT',9,teal,True)
for j in range(8):
    for pos,k,col in [(0,'hash',blue),(20,'quad',teal)]:
        v=a[k]['load'][j]/sp['total']*8*78
        box(70+59*j+pos,604-v,16,v,col)
    txt(83+59*j,619,j+1,8,muted)
line(55,526,541,526,red,.8)
para(656,'八分区时，站号哈希的峰均比为 1.101，四叉树结合 LPT 后为 1.034，固定网格结合 LPT 为 1.013。六种规模下后者均最均衡。规则网格在本数据上提供了足够细的分配单元，平衡收益不能全部归给四叉树。')
note(716,'Java Partitioner 与 Python 对 24 组分配逐项核对一致。统计针对合并前的站点事件，未计其他键、序列化字节与节点争用。该指标无法直接推出集群耗时。',58)
page()
head(4,'04    需求预测','在每个高峰开始前预测净流量')
para(138,'选择第一季度至少有 300 次借还的 1,821 个站点。每个站点、每个高峰预测一次 F = 归还 − 借出。工作日按周一至周五定义，保留节假日。早峰从 7 时开始，晚峰从 17 时开始，均持续两小时。')
table(199,[113,250,136],[['时间范围','任务','样本数'],['1–3 月','确定站点、坐标及初始聚类','仅构建先验'],['4–10 月','拟合模型','553,584'],['11 月','验证与主模型选择','80,124'],['12 月','滚动留出测试，模型参数冻结','76,482']],25)
section(364,'25 项输入如何限制时间泄漏')
para(390,'输入包括星期、月份、峰段、假日标记，前一个工作日、前一天和上周同峰净量，过去 5 与 20 个工作日的统计量、借还量，邻近 6 站的历史净量、坐标和 4 个聚类指示变量。测试期间只滚动更新已经发生的历史观测，不使用当前峰的订单。')
para(474,'天气取纽约中心单点的 ERA5 小时再分析，含气温、降水、风速及累计三小时降水。使用高峰前两小时的时间标签，全年共 8,760 条小时记录。这些数据是历史重建值，线上应改接当时可获得的观测或预报。')
section(550,'描述与预测使用不同的聚类')
para(577,'先对工作日早晚峰日均净量、日均借还量及周末日均借还总量做标准化，再用 K-Means 分组。地图展示全年 K=3 至 6 的结果。预测只使用一季度单独拟合的 K=4 标签，避免读入未来信息。')
note(646,'Spark 3.5.1 MLlib 在 local[3] 模式下运行。24 个训练分区，24 轮提升，树深上限 5，拟合用时 94.371 秒。该数值不含特征构建和预测。Spark 输出作为独立方案进入后续调度。',69)
para(744,'所有站点共享一个天气序列，局地降水差异未建模。低活跃与新站点不参与预测，但计入全市失衡。',size=9.5,col=muted)
page()

head(5,'05    模型对照','天气有帮助，空间特征的增益有限')
para(139,'按 11 月平均绝对误差（MAE）在六个主模型中选出完整直方图梯度提升。另做两项消融，保持树参数不变。下表的方向准确率只统计实际净流量绝对值至少为 5 的样本。误差单位为每站每峰的辆次。')
rows=[['模型','验证 MAE','测试 MAE','测试 RMSE','方向准确率']]
for k,l in [('lag7','上周同期'),('mean20','近 20 个工作日均值'),('mean5','近 5 个工作日均值'),('rf','随机森林'),('spark','Spark GBT'),('gb','完整梯度提升'),('dry','消融 · 去天气'),('nongeo','消融 · 去空间和聚类')]:
    a,b=scores['metrics'][k];rows.append([l,f"{a['mae']:.4f}",f"{b['mae']:.4f}",f"{b['rmse']:.4f}",f"{b['direction']:.2%}"])
table(201,[147,83,83,93,93],rows,23)
txt(48,446,'图 3   12 月逐日 MAE，早晚峰合计',10,navy,True)
txt(340,446,'20 日均值',9,blue,True);txt(455,446,'完整模型',9,teal,True)
for v in (1.5,2,2.5,3):
    yy=583-(v-1.5)*70;line(78,yy,540,yy,'#dce6e7',.6);txt(70,yy+2,v,8,muted,False,True)
for i,(date,x,b) in enumerate(scores['daily']):
    xx=80+22.7*i
    if i%4==0:txt(xx-11,601,date[5:],8,muted)
    for j,v,col in [(1,x,teal),(2,b,blue)]:
        yy=583-(v-1.5)*70
        if i:line(xx-22.7,583-(scores['daily'][i-1][j]-1.5)*70,xx,yy,col,1.5)
        c.setFillColor(hexcol(col));c.circle(xx,H-yy,2.2,stroke=0,fill=1)
para(638,'完整模型的 MAE 比 20 日均值低 13.82%，比 5 日均值低 7.87%。以日期为单位配对重采样 5,000 次，相对 20 日均值的 MAE 改善量 95% 百分位区间为 [0.216, 0.501]。仅有 21 天，且相邻日期可能相关。')
note(703,'去掉天气，测试 MAE 增至 2.198。去掉空间与聚类后 MAE 略降至 2.138，RMSE 略升。空间信息对筛选可调运站对仍有直接用途，但不能声称它提高了所有预测指标。',66)
page()
head(6,'06    多目标调度','把预测变成有容量限制的调运方案')
section(137,'可行站对与模拟库存')
para(163,'将预测净流入站设为调出端，预测净流出站设为调入端。KD 树只连接相距不超过 2 km 的异向站点。容量 C 取 8 加两倍的一季度日均借还总量平方根的四舍五入值，再限制在 10 至 48 个车位。初始库存为 C 的一半向下取整。')
para(246,'每站调运量不超过预测净量绝对值的整数部分、库存或空位，以及单站 10 辆的上限。每峰全网预算 B 取 100、200、400 辆。每个高峰独立回放，库存不跨峰结转。距离采用局部平面直线距离，允许跨河候选。')
section(326,'边际收益与最小费用流')
para(352,'为避免把预测值视为确定需求，设各站波动尺度 σ = max(1, 1.4826 × MAD)，MAD 是近 20 个工作日同峰净流量的中位绝对偏差。以正态近似给第 n 辆车计算沿预测方向继续抵消失衡的收益。')
note(410,'gᵢ(n) = 2 Φ((|预测净量| − n + 0.5) / σᵢ) − 1。每辆费用为 λ × 距离（km）减去两端各自的边际收益。Φ 为标准正态分布函数。该分值是风险调整的启发式近似，未进行概率校准。'.replace('ᵢ','i'),69)
para(511,'每一站按边际单位创建容量为 1 的边，站对之间的容量为 10。源点与汇点间设置零费用旁路，允许保留未用预算。将费用放大 1,000 倍并取整，用 OR-Tools 求解整数最小费用流。λ 越高，长距离运输受到的惩罚越大。')
section(592,'对照与评价')
para(620,'不调度给出基准。就近方案使用相同预测和约束，按距离从小到大分配。另固定 λ=0.6 比较 20 日均值、Spark 与完整模型。对完整模型取六档 λ，每档预算各九个策略，合计 1,134 次回放。')
para(690,'累计绝对净失衡 L 为逐站逐峰的 |实际净流量 + 调入 − 调出| 之和。降幅为 1 − L方案 / L不调度。每车公里指一辆自行车移动一公里。若某站某峰的绝对净失衡上升，计一次加重站次。')
page()
head(7,'07    调度回测','每峰最多 200 辆，值得多运多远？')
para(139,'固定 12 月 21 个工作日的 42 个高峰，使用同一批订单。所有方案在模型求解后才读取该峰实际净量进行评价。运输量为每峰均值，降幅按累计值计算。')
rows=[['调度方案','累计 L','降幅','车公里 / 峰','加重站次'],['不调度','244,702','—','0','0']]
for k,title in [('near','就近优先'),('history','历史均值 · λ=0.6'),('spark','Spark · λ=0.6'),('0','完整模型 · λ=0'),('0.6','完整模型 · λ=0.6'),('2','完整模型 · λ=2'),('4','完整模型 · λ=4')]:
    p,km,n,bad,base,loss=pol['200/'+k]
    rows.append([title,f'{loss:,}',f'{p:.2f}%',f'{km:.1f}',f'{bad:,}'])
table(187,[141,87,75,105,91],rows,23)
txt(48,429,'图 4   完整模型的六档距离惩罚，横轴为每峰车公里，纵轴为失衡降幅',10,navy,True)
for j in [2,3,4,5]:
    y=593-(j-2)*42;line(80,y,535,y,'#dbe4e6',.7);txt(70,y+2,str(j)+'%',8,muted,False,True)
for j in (0,50,100,150,200,250,300):txt(75+j*1.4,611,j,8,muted)
last=None
for k in ['4','2','1.2','0.6','0.2','0']:
    p,km=pol['200/'+k][:2]
    x=80+km*1.4;y=593-(p-2)*42
    if last:line(*last,x,y,teal,1.6)
    c.setFillColor(hexcol(red if k=='0.6' else teal));c.circle(x,H-y,3.5,stroke=0,fill=1)
    txt(x-10,y-9 if k not in ['1.2','0.2'] else y+17,'λ='+k,8,navy)
    last=(x,y)
para(646,'将 λ 从 0 提至 0.6，运输量减少约 66.7%，降幅损失约 0.46 个百分点。相同 λ 下，完整模型在 37 个高峰比历史均值方案的残余失衡更小，但累计加重站次也更多。以全市总量为目标不能保证每站受益。')
note(708,'λ=0.6 用于演示距离惩罚与调度效果的折中。它没有经过独立月份的最优性验证。就近策略的运输量更低，直接比较降幅会混入距离差异。下一页固定求解器和 λ，单独更换预测输入。',65)
page()
impact=get('impact')
case=impact['200'];paired=case['pairs'];tot=case['total']
assert (tot['gain'],tot['negative'],paired['history']['wins'])==(10350,141,37)
head(8,'08    配对比较','预测误差降低后，调度也会改善吗？')
para(137,'同一高峰内，取对照方案剩余失衡减去完整模型方案剩余失衡，差值为正表示完整模型占优。固定每峰 200 辆上限和 λ=0.6。20 日均值和 Spark 两组均使用相同的最小费用流求解器。')
section(201,'图 5    完整模型相对 20 日均值的逐峰净改善（辆次）')
get_dates=get('dispatch')['dates']
vals=paired['history']['diff']
from math import ceil
unit=ceil(max(map(abs,vals))/40)*20
scale=95/(unit*2)
for v in (-unit,0,unit,unit*2):
    yy=337-v*scale
    line(80,yy,544,yy,'#95acb2' if v==0 else '#dbe6e8',.8)
    txt(73,yy+3,str(v),8.5,muted,False,True)
for j,v in enumerate(vals):
    x=82+22*(j//2)+9*(j%2)
    box(x, min(337,337-v*scale),7,max(1,abs(v)*scale),blue if j%2==0 else teal)
    if j%4==0:txt(x-4,400,get_dates[j//2][5:],8,muted)
box(80,216,9,9,blue);txt(96,224,'早峰',9,muted)
box(144,216,9,9,teal);txt(160,224,'晚峰',9,muted)
txt(545,224,'横轴为 12 月工作日，保留节假日',8.5,muted,False,True)
rows=[['对照策略','胜 / 平 / 负','累计净改善','每峰均值','95% 重采样区间']]
for k,l in [('history','20 日均值'),('spark','Spark GBT'),('near','就近优先'),('none','不调度')]:
    v=paired[k];w,t=v['wins'],v['ties']
    rows.append([l,f'{w} / {t} / {42-w-t}',f"{v['gain']:,}",f"{v['avg']:.2f}",'[%0.2f, %0.2f]'%tuple(v['ci'])])
table(424,[96,92,91,78,142],rows,25)
para(578,'相较 20 日均值方案，平均每峰多抵消 36.29 辆次。两组平均运输量为 103.47 和 103.11 车公里，接近但未严格匹配。依次剔除一天再估计，均值在 34.70 至 38.50 之间，未因某一天而反转。')
para(648,'相较就近方案，平均每峰多抵消 113.38 辆次，但运输量从 45.83 增至 103.47 车公里。该对比包含策略与运输距离的共同变化。')
note(706,'以日为单位有放回抽取 21 天，同一天早晚峰一起抽取。重复 5,000 次，取均值的 2.5% 与 97.5% 分位数。仅覆盖一个月，未消除跨日相关性，区间用于描述样本波动。',66)
page()
head(9,'09    站点影响与运力','总量改善之下，哪些站点承担了代价？')
para(137,'设某站一峰实际净流入为 f，净调入量为 x。该站改善量为 |f| − |f+x|。例如实际净流入 4 辆、调出 3 辆时，失衡减少 3 辆次。若实际净流出 4 辆，同样操作会让失衡再增加 3 辆次。')
section(200,'图 6    每峰上限 200 辆时，改善与加重如何相抵')
for j,(name,value,col) in enumerate([('改善站次合计',tot['good'],teal),('加重站次合计',tot['bad'],red),('全市净改善',tot['gain'],navy)]):
    y=224+j*30;txt(48,y+10,name,10,muted);w=value/13071*317;box(146,y,w,13,col);txt(545,y+11,f'{value:,} 辆次',10,col,True,True)
para(339,'7,399 个参与调运的站点高峰中，5,547 个改善，1,722 个加重，130 个不变。按站汇总，784 站中有 585 站改善、58 站持平、141 站加重。后者有 29 站参与了至少 5 次调度。')
section(404,'12 月 25 日早峰的反例')
para(430,'调运 200 辆后，89 站共改善 110 辆次，190 站共加重 248 辆次，12 站持平。全市失衡从 1,296 增至 1,434。晚峰也增加了 36 辆次。两峰均计入总结果，单日反例不足以确定假日停调规则。')
section(502,'运力上限越高，平均每辆的改善越小')
rows=[['每峰上限','实际调运总量','失衡降幅','每峰车公里','每辆净改善','累计加重站数']]
for k,o in impact.items():
    stats=o['total'];rate,km=pol[k+'/0.6'][:2]
    rows.append([k+' 辆',f"{stats['moved']:,}",f'{rate:.2f}%',f'{km:.2f}',f"{stats['gain']/stats['moved']:.2f}",str(stats['negative'])])
table(522,[69,91,73,85,83,98],rows,25)
para(650,'每辆净改善以累计改善除以实际调运量。提高预算后，总失衡继续下降，平均每辆的改善却从 1.32 降至 1.13。各预算下求解器重新选择线路，参与站点集合也会变化。')
note(712,'每峰上限 200 辆时，W 74 St & Columbus Ave 站参与调运 20 次，其中 16 次失衡加重，累计多出 43 辆次失衡。可优先核实该站库存和需求。历史订单未记录无车时放弃的骑行。',61)
page()
bench=json.loads((root/'emr/summary.json').read_text(encoding='utf8'))
full=bench['42']
assert round(full['speedup']['local24'],2)==1.42
labels=[('local2','本机 2 线程'),('local8','本机 8 线程'),('local14','本机 14 线程'),('local24','本机 24 线程'),('limited','云端受限组'),('emr','云端并行组')]
head(10,'10    分布式实验设计','同一份订单，怎样做可比的测试？')
section(135,'只改变执行环境，保留同一份输入和算法')
para(161,'将 12 月 CSV 按约 10 MiB 切分，补齐末行后独立压缩。42 个 gzip 分片按序拼为 115.27 MiB，索引记录各片偏移、长度、行数和摘要。小、中样本取前 4、20 片，彼此嵌套，反映处理规模，不能用于推断全月骑行行为。')
for i,(title,sub) in enumerate([('并发读取','本地磁盘 / OSS'),('清洗与归并','每片先累加'),('跨分区合并','8 个归约分区'),('回收与校验','排序后比对摘要')]):
    x=48+128*i;box(x,228,115,49,pale);txt(x+9,248,title,10.5,teal,True);txt(x+9,266,sub,9,muted)
    if i<3:line(x+115,252,x+128,252,teal,1.2)
rows=[['输入片数','原始行数','有效骑行','结果键数','SHA-256 前 12 位']]
for n,v in bench.items():rows.append([n,f"{v['raw']:,}",f"{v['valid']:,}",f"{v['keys']:,}",v['sha256'][:12]])
table(299,[75,104,98,85,137],rows,25)
para(425,'分片内对借、还事件分别按站号与 AM、PM、其余时段累加，并累计质量计数和有效时长。Python csv 模块独立重读原始分片，生成三份完整排序表。六个应用的 60 条记录均匹配相应摘要，每次借、还总数分别等于有效骑行数。')
section(501,'两个云端应用为何申请相同资源')
para(527,'杭州 EMR Serverless Spark 3.5.2，CPU 模式，动态分配关闭。Driver 和每个执行器均为 2 核、8 GB。两次均申请 8 个执行器。开发队列初始只有 6 CU，首个应用仅有 1 个执行器参与 Map。把开发队列上限调到 26 CU 后，整月三轮均实测 7 个。工作空间总上限始终为 32 CU。')
para(617,'单机 Spark 3.5.1 读取同一文件，分别用 2、8、14、24 个工作线程。14 用于接近云端整月参与的执行槽数，24 对应 i7-14650HX 的全部逻辑处理器。两档较高并行度为后续补测。')
note(690,'计时从构造 RDD 开始，覆盖读取、分片校验、解压、清洗、归并、Shuffle 和 collectAsMap。排队、环境启动、结果排序校验与最终写出单列考虑。每个应用先用全月预热，再按小中大、中大小、大小中轮换三轮，没有显式缓存 RDD。',77)
page()
head(11,'11    分布式实验结果','整月聚合的加速比为 1.42')
para(134,'整月 2,204,874 笔输入，云端并行组中位用时 1.8730 秒，单机 24 线程为 2.6628 秒。每次减少 0.7898 秒，吞吐量由约 82.8 万行/秒增至 117.7 万行/秒。加速比取单机中位数除以云端中位数。')
section(201,'图 7    单机 24 线程与云端并行组的处理时间')
for i,(n,name) in enumerate([('4','21.3 万行'),('20','105.4 万行'),('42','220.5 万行')]):
    v=bench[n];y=236+55*i
    txt(48,y+11,name,10,navy,True)
    for j,(k,col) in enumerate([('local24',blue),('emr',teal)]):
        t=v[k]['median'];w=106*t;box(129,y+j*17-4,w,11,col);txt(135+w,y+j*17+5,f'{t:.3f}',9,muted)
    txt(547,y+12,f"{v['speedup']['local24']:.2f}×",13,red if i==0 else teal,True,True)
for x,t,col in [(48,'单机 24 线程',blue),(163,'云端并行组',teal)]:
    box(x,388,9,9,col);txt(x+14,396,t,9,muted)
txt(547,396,'条长为三轮耗时中位数，单位为秒',9,muted,False,True)
rows=[['执行环境','小样本 / 秒','中样本 / 秒','整月 / 秒','整月相对加速比']]
for k,name in labels:
    rows.append([name,*[f"{v[k]['median']:.4f}" for v in bench.values()],f"{full['speedup'][k]:.2f}×" if k!='emr' else '1.00×'])
table(416,[115,89,89,86,120],rows,24)
txt(48,603,'末列为该行整月耗时除以云端并行组整月耗时。受限组与并行组位于同一云端工作空间。',8.9,muted)
para(636,'以 8 线程为基线会得到 2.99 倍。改用实测最快的整月单机配置，优势仍有 1.42 倍。即便将最慢的一轮云端计算（2.3327 秒）与最快的一轮单机 24 线程（2.6532 秒）比较，仍有约 1.14 倍。')
note(708,'小样本仅有 4 个 Map 分片，更多执行器无法进一步拆分它们。单机 14 线程仅用 0.5539 秒，云端用时 0.8275 秒。随着分片增多，并行计算才有机会抵消远程读取与调度开销。',61)
page()
head(12,'12    并行证据与异常分析','为什么有一轮云端反而更慢？')
section(136,'从任务日志核实并行程度')
para(162,'SparkListener 在每个任务结束时收集执行器、主机标识、起止时间和 Shuffle 指标。下表为并行组的原始测量。重叠指两个不同主机标识上的 Map 调度至结束区间的最大交集。')
rows=[['数据量 / 轮次','耗时 / 秒','执行器','主机标识','重叠 / ms','最慢 Map / ms']]
for n,lab in [('20','中样本'),('42','整月')]:
    g=bench[n]['emr']
    for i in range(3):
        rows.append([lab+' / '+str(i+1),f"{g['sec'][i]:.4f}",*[str(g[col][i]) for col in ('executors','hosts','overlap_ms','map_max_ms')]])
table(215,[102,70,65,73,81,108],rows,24)
para(407,'整月每轮均有 42 个 Map 和 8 个结果任务。三轮分别有 667、542、992 毫秒的跨主机重叠。主机标识可能对应容器，无法据此确定底层物理机数。受限组也记录到 1,232,975 字节远程 Shuffle 读取，仅凭该指标不足以证明多执行器并行。')
section(484,'最慢任务会改变对中等数据量的判断')
para(510,'第三轮中样本用时 6.6141 秒，最慢 Map 达 6.019 秒，约为该轮中间位置任务（0.542 秒）的 11.1 倍。该轮无任务失败。长尾与整轮变慢同时出现，现有记录无法区分对象读取延迟、节点争用和运行时停顿。')
para(579,'保留该轮时，中样本的单机与云端中位数之比为 1.08，改用均值之比只有 0.46。整月按均值计算仍有 1.38 倍。每组只有一个应用内的三次重复，无法据此估计跨时段的服务稳定性。')
note(657,'实际选择取决于工作负载。三种规模各三次的累计计时为单机 14.13 秒、云端 17.51 秒。并行组从提交到结果文件出现约 107 秒，包含启动、预热、九次计算与写出。一次性小任务优先用本机，持续做整月批处理才值得评估云端。',79)
txt(48,765,'实测记录    jr-0d2419217e54829b（受限）    /    jr-d980b484adc7b203（并行）    ·    emr/evidence',8.6,muted)
page()
head(13,'13    结论与复现','从工程指标回到调度决策')
section(136,'可复现实验与工程取舍')
para(162,'Windows 11，i7-14650HX，16 GB 内存，Java 17，Python 3.13。全年 CSV 分月聚合，避免一次装入内存。按距离检索时用相同的 500 个查询中心和 1 km 半径，各执行五轮，逐次校验站号集合。')
import statistics
times=[f'{statistics.median(v):.3f}' for v in sp['benchmark'].values()]
table(224,[143,89,89,89,89],[['500 次查询','扫描','网格','四叉树','KD 树'],['耗时中位数 / ms',*times]],26)
para(304,'索引构建时间未计入。小规模站点上，KD 树实现查询最快，四叉树更适合展示密度差异。数据分配优先比较固定网格加 LPT 与站号哈希。查询用时、分区均衡性和多机加速是三个独立指标。')
section(384,'复现实验与适用边界')
para(410,'打开 BikeFlow.html 的“站点影响”定位异常高峰，在“集群实测”切换基线。运行 python verify_results.py 可离线核对结果。emr 目录含原始计时、独立参考表、分片清单、程序与部署参数。')
para(480,'云端读同地域 OSS，本机读本地磁盘。处理器、内存、Spark 补丁版本和测试时间有差异。加速比反映这两套环境的实际表现，不能归因于某一种分区算法，也不能外推到全年训练与调度。')
section(555,'研究边界与参考资料')
para(581,'本实验沿用共享单车再平衡研究的站点调运问题 [4]，使用历史订单近似需求。实际无车时未完成的订单不可见，也未求解货车路线。后续需用库存快照、路网与假日样本验证站点可行性。')
for j,(label,url) in enumerate([
('Citi Bike System Data · 2023 年纽约历史骑行归档','https://s3.amazonaws.com/tripdata/2023-citibike-tripdata.zip'),
('Open-Meteo · Historical Weather API，ERA5 再分析，CC BY 4.0','https://open-meteo.com/en/docs/historical-weather-api'),
('NYC Department of City Planning · Borough Boundaries，已简化','https://data.cityofnewyork.us/City-Government/Borough-Boundaries/gthc-hcne/data'),
('O’Mahony & Shmoys. Data Analysis and Optimization for (Citi)Bike Sharing. AAAI, 2015.','https://doi.org/10.1609/aaai.v29i1.9245'),
('Apache Spark MLlib · Classification and regression','https://spark.apache.org/docs/3.5.1/mllib-ensembles.html'),
('Google OR-Tools · Minimum Cost Flows','https://developers.google.com/optimization/flow/mincostflow')]):
    y=652+j*21
    txt(48,y,'['+str(j+1)+'] '+label,9,teal)
    c.linkURL(url,(48,H-y-3,540,H-y+11),relative=0)
page()
c.save()
