"""Build the spatial study library, within-board contrasts, and the offline atlas projections."""
from space import *
from urllib.parse import quote
from html import escape
from compose_cards import js,md,brief
import numpy as np
HERE=Path(__file__).resolve().parent
REF=HERE.parent/'references'
def put(p,s):
    require(p.resolve().is_relative_to(L3.resolve()),p)
    p.parent.mkdir(exist_ok=True,parents=True);t=p.with_suffix(p.suffix+'.part');t.write_text(s,'utf8');t.replace(p)
def f(n):return f'{n:.4f}'.rstrip('0').rstrip('.') if num(n) else 'UNKNOWN'
def co(t):return ', '.join(map(f,t))if t else 'UNKNOWN'
def pc(t):return f'{t*100:.1f}%' if num(t)else 'UNKNOWN'
def band(xs):
    if len(xs)==0:return None
    return [len(xs),*[round(float(np.percentile(xs,a)),5)for a in (25,50,75)]]
def med(t):return f(t[2])if t else '—'
def contrast(b):
    if not b['stats']['exact'] or b['panel'] or b['stats']['outside']:return []
    seen=Counter(i for z in b['blocks']for i in z['ids']);pcs={c['id']:c for c in b['objects']}
    scope=defaultdict(list)
    for z in b['blocks']:
        subset=[pcs[i]for i in z['ids']if seen[i]==1 and pcs[i]['ref']]
        if len(subset)>=3:scope[z['page']].extend((z['line'],v)for v in subset)
    answer=[]
    for p,v in scope.items():
        if len({z for z,c in v})<2:continue
        a=np.array([[c['x'],c['y']]for z,c in v]);labels=np.array([z for z,c in v])
        x,y=np.triu_indices(len(v),1);same=labels[x]==labels[y]
        dist=np.hypot(*(a[x]-a[y]).T)
        u=band(dist[same]);w=band(dist[~same])
        if not w[2]:continue
        answer.append(dict(page=p,groups=len(set(labels)),objects=len(v),within=u,between=w,ratio=round(u[2]/w[2],5)))
    return answer
def abbr(c):return md(c['ref'] or c['id'])+' '+{1:'顶',2:'底'}.get(c.get('layerId'),'?')+' ('+co([c['x'],c['y']])+')'
def renderboard(b,rows):
    z=b['outline'];s=b['stats'];c={o['id']:o for o in b['objects']};ans=[
        f"## {b['code']}　{md(b['boardTitle'] or b['title'])}　{z['mode']}",
        f"PCB `{b['uuid']}`　板组 `{b['board'] or 'UNKNOWN'}`　源行 {b['first']}～{b['last']}。启用铜层候选 {co(b['layers'])}。拼板开关 {'开'if b['panel']else '未见开启'}。",
        f"外形候选跨度 {co(z['sizeMM'])} mm，环面积 {f(z['areaMM2'])} mm²。原生包围范围 {co(z['bounds'])}。板框原行 {brief(map(str,z['rows']),8)}。"]
    if z['mode']!='EXACT_JOIN':ans.append('先查原始轮廓，禁止直接套用外包矩形。未配对端点举例 '+brief((co(t)for t in z.get('unpaired',[])),3)+'。')
    ans.append(f"带位号顶面 {s['top']}、底面 {s['bottom']}，锁定实例 {s['locks']}。焊盘钻孔 {s['holes']}，孔槽待核图形 {s['markers']}，区域 {s['regions']}，其中含 COMPONENT {s['componentZones']}。机械相关原始对象 {s['withMechanical'] and '有' or '未见'}。")
    if b['occupancy']:
        h=b['occupancy']
        ans.append(f"框外锚点候选 {s['outside']}。库图形和焊盘包围框的板内并集占比，顶 {pc(h['1']['fraction'])}，底 {pc(h['2']['fraction'])}，两面投影交叠 {pc(h['overlap'])}。仅描述投影。")
    if not c:ans.append('未见器件，保留板框、区域和机械证据。')
    else:
        order=sorted(c.values(),key=lambda a:(not bool(a.get('locked')),a['kind']not in ['连接器','开关按键','机械/标识'],a['edgeDist']if a['edgeDist']is not None else 0))
        anchors=[a for a in order if a.get('locked') or a['kind']in ('连接器','开关按键','机械/标识')]
        ans.append('**先检查机械候选，再回看两面实体**　优先列出锁定对象和接口等候选，缺少时列边缘样本。距离按锚点到最近环，开孔、外壳和插拔另查。')
        table=['|位号、面、位置 mil|对象与原行|类别候选|角度|锁定|最近环 mil|投影越线候选|','|---|---|---|---|---|---|---|']
        for a in (anchors or order)[:18]:
            code=lambda v:'未知' if v is None else '是' if v else '否'
            table.append(f"|{abbr(a)}|{md(a['id'])} · {a['line']}|{md(a.get('kind'))}|{f(a.get('angle'))}|{code(a.get('locked'))}|{f(a['edgeDist'])}|{code(a['projectedOut'])}|")
        ans.append('\n'.join(table))
    if b['regions']:ans.append('区域的原行、层和作用项　'+brief((f"{a['line']} 层 {a.get('layerId')} "+md('/'.join(a.get('prohibitType')or ['未知'])) for a in sorted(b['regions'],key=lambda r:'COMPONENT' not in (r.get('prohibitType')or []))),6)+'。封装内区域的层号为库内原值，须核面别。')
    if b['blocks']:
        tbl=['|图纸与框行|匹配数|顶 / 底|锚点范围 mil|器件举例|','|---|---|---|---|---|']
        for a in sorted(b['blocks'],key=lambda a:(a['page'],a['line'])):
            tbl.append(f"|{a['page']} · {a['line']}|{len(a['ids'])}|{a['sides'].get('1',0)} / {a['sides'].get('2',0)}|{co(a['bounds'])}|{brief((md(c[i]['ref'])for i in a['ids']))}|")
        ans.append('\n'.join(tbl))
    else:ans.append('未得到可同时对应原图框和图板脚的归组。按接口、主器件和端点重新分区。')
    for a in rows:ans.append(f"{a['page']} 同框器件对的中心距中位数 {f(a['within'][2])} mil，跨框 {f(a['between'][2])} mil。只比较可唯一归框的锚点。")
    if b['nets']:
        ns=sorted(b['nets'],key=lambda a:(len(a['zones'])<2,len(a['ids'])>6,len(a['sides'])<2,len(a['ids'])))
        ans.append('**预留交接空间**　先看下列同网的实体端点。查 net 复核焊盘和返回端。多点同网没有指定信号方向。\n\n'+'\n'.join('- '+md(a['net'])+'　'+brief((abbr(c[i])for i in a['ids']),4)for a in ns[:4]))
    return '\n\n'.join(ans)
def view(b):
    z=b['outline']
    def paths(rs):return [[a['line'],a.get('owner'),a.get('layerId'),a.get('prohibitType'),s] for a in rs for s in a['geometry']]
    return dict(code=b['code'],title=b['boardTitle'] or b['title'],mode=z['mode'],rings=z['rings'],loose=z['loose'],bounds=z['bounds'],size=z['sizeMM'],stats=b['stats'],
     parts=[[c['id'],c['ref'],c['layerId'],c['x'],c['y'],c['span'],c['line'],c.get('locked'),c['footName']]for c in b['objects']],
     holes=[[h['line'],*h['at'],h['shape'].get('width'),h['shape'].get('height'),h.get('id')]for h in b['holes']],
     keep=paths(b['regions']),marks=paths(b['markers']),groups=[[g['page'],g['line'],g['ids']]for g in b['blocks']],
     nets=[[v['net'],v['ids']] for v in b['nets']])
QUEST={
1:'先找 R4 和 C11 所在的不同支路，区分反馈空间和连接器旁的测量接入空间。',
3:'沿 U12、LED 和控制器识别两端，比较相邻通道前先指认板框未配对端点。',
6:'顶面遮掉后看 L2 和 U8。列出底面转换区与顶面操作区的重叠和返回端，再查四角机械留白。',
14:'找 X7 的对外接入方向，把 U139 和 U48 的不同面写清楚。将圆弧复核和协议专项留作独立项。',
17:'从 HDMI1 的外壳伸出方向向内分区。把跨面支路和主接口带分开预算，勿用 CEC 一条线代替整组。',
20:'比较 D10、U17 和 R54 的相对位置。外部引入、保护支路和转换器主体各留哪一段？',
25:'在 FPC7 旁画出插接和翻盖方向待核区。沿 R11 和 R129 找上拉或选配空间，回图确认作用。',
35:'先列 U5 和 U3 两端，核对机壳与电池可能占用的高度。仅从端点关系能否定外壳？',
36:'找 R36、R37 与 U1 对应的两面。比较共用投影区域与分开占面的装配代价。',
41:'定位 USB2 与 D2 的接入侧，圈出插头进入和保护件分支的不同需求。回到原框确认接近路径。',
60:'找到 U1 和 U1314 的位置。调试端与被测点之间留出探针、夹具和返回端的空间。',
72:'查排针 H3 和处理器 U2。叠上子板、配对插座与固定件高度后，哪些主板区域要重算？',
106:'从 J12 向 U24 和 U27 追入口。端点角色或极性冲突先挂起，保留接口带但不指定最终通路。',
121:'比较 U151 与 U154 在两个面上的投影。通信口与定位模块的净空分别取自什么机械资料？',
139:'把 J1 的接近面、U4 主区和 R91 的辅助区分层，接插件接触面未知时不决定上下翻转。',
159:'在 U1、U10 间预留接口交接和连续参考区域。按整组而非单个 RXD1 估计空间。',
164:'先锁 P8 的外部插拔空间，再查与 U4 的关系。将控制端和功率端的空间分别列出。',
170:'底面 U35 与 U36 周围的控制条件如何回到面板？先排除板外实例，再考虑操作区。',
174:'在底面找 U5 和 U6，把选择端与数据组作为两种预算。板框未确认前不对边距作承诺。',
190:'比较 R2 所在支路和 U1、U3 主区的跨度。分开估计接口、测试和参考区。',
10003:'先定位 U1 与 U12 之间的交接端，再找 R40。预留控制域和功率域之间的返回位置，不能只按 PWM 名字划域。',
20022:'按 U77 前后的网络分别留范围。比较 R66、R172、R174 的选配空间和换装方向。'}
def lesson(v,target,rel):
    n=v['no']
    b,k=next((b,k)for b in v['boards']for k in b['nets']if k['net']in target['nets'])
    a=[f"## {md(v['group'])} · [{n:03} {b['code']}]({rel})",QUEST[n],
       f"先查 `python -B -X utf8 08_Skills/jlc-drawing-replay/scripts/space.py net {n} {b['code']} '{k['net']}'`。板框 {b['outline']['mode']}。"]
    cs=parts(b,k['ids']);a.append('实测锚点　'+brief((abbr(c)+' 行 '+str(c['line']) for c in cs),8)+'。')
    a.append('锚点范围 '+co(k['bounds'])+' mil。对照第一层，'+md(target['stop']))
    return '\n\n'.join(a)
def build():
    idx=['# PCB 空间规划 · 第三层','[空间对照](空间对照.html) · [实操手册](../../../08_Skills/jlc-drawing-replay/references/第三层PCB空间规划.md) · [22 类练习](22类空间练习.md) · [分组对照](分组比较.md) · [方法边界](核验与边界.md)',
         '编号进入逐板卡。独立记录每个 PCB 文档。双面按带位号实例所在面计。直接闭合只说明轮廓端点，不代表可制造。']
    qs=['# 从原图分组走到实板分区','每类选第一层的一个网络，先做题，再在[空间对照](空间对照.html)里输入完整网名。统一顶视，数值为源文件 mil。看不到的端点要查原图和板端记录。题目涉及外壳时将缺失尺寸记为 UNKNOWN。']
    targets={d['no']:d for d in read(REF/'第一层案例.json')}
    categories=defaultdict(list);stats=defaultdict(Counter);trials=defaultdict(list);cases=[];modes=Counter();menu=[];scores=defaultdict(Counter);measurements=[]
    for it in read(OUT/'目录.json'):
        n=it['no'];g=it['group'];code=f'{n:03}'
        if it['state']=='MISSING':
            categories[g].append(f"|{code}|缺包 UNKNOWN|—|—|—|—|—|");continue
        v=project(n);d=read(raw(n));s=Counter(v['stats']);rel=f'逐工程/{g}/{code}.md';url=quote(rel,safe='/')
        card=[f"# {code}　{md(v['name'])}",f"工程 `{v['uid']}`　摘要 `{v['sourceSHA']}`",
          f"[目录](../../第三层目录.md) · [交互图](../../空间对照.html#{n}) · [板面底稿](../../板面底稿/{code}.json) · [空间量测](../../空间量测/{code}.json) · [证据边界](../../核验与边界.md)",
          '坐标沿用 mil，统一顶视，向上 Y 增。下文框行指第二层原理图的矩形原行。区域与机械投影未经装配核实。']
        if not v['boards']:card.append('无 PCB 文档，空间规划 UNKNOWN。')
        for b,raw_b in zip(v['boards'],d['boards']):
            require(b['uuid']==raw_b['uuid'] and b['sha256']==raw_b['sha256'],'板版本')
            for k,a in raw_b['fit'].items():scores[k].update(a)
            modes[b['outline']['mode']]+=1
            t=contrast(b);card.append(renderboard(b,t))
            if t:
                value=statistics.median(x['ratio']for x in t)
                cases.append(dict(no=n,code=b['code'],group=g,ratio=value,pages=t))
                for key in (g,'全部'):trials[key].append(value)
            if b['stats']['exact'] and not b['panel'] and not b['stats']['outside'] and b['stats']['both']:
                measures=b['occupancy'];measurements.append([n,b['code'],measures['1']['fraction'],measures['2']['fraction'],measures['overlap']])
        for key in (g,'全部'):
            stats[key].update(s);stats[key].update(projects=1,withPCB=int(bool(s['boards'])),populated=int(bool(s['withRefs'])))
        put(L3/rel,'\n\n'.join(card)+'\n')
        categories[g].append(f"|[{code}]({url})|{md(v['name'])}|{s['boards']}|{s['exact']}|{s['both']}|{s['zones']}|{s['crossZone']}|")
        if n in targets:qs.append(lesson(v,targets[n],url))
        menu.append([n,g,v['name'],len(v['boards']),rel])
        put(L3/'图册数据'/f'{code}.js','window.loadPCB('+js([n,[view(b) for b in v['boards']]])+');\n')
    for g,rows in categories.items():
        idx.extend(['## '+md(g),'\n'.join(['|编号|工程|PCB|直接闭合|双面|框映射|跨框网|','|---|---|---|---|---|---|---|']+rows)])
    require(len(qs)-2==len(categories)==len(targets)==len(QUEST),'分类练习未齐')
    put(L3/'第三层目录.md','\n\n'.join(idx)+'\n');put(L3/'22类空间练习.md','\n\n'.join(qs)+'\n')
    write(L3/'图册索引.json',menu)
    bands={k:band(a) for k,a in trials.items()};r=bands['全部'];stat=stats['全部']
    proj=defaultdict(list)
    for a in cases:proj[a['no']].append(a['ratio'])
    grouped=[statistics.median(a) for a in proj.values()]
    two=[band([a[k]for a in measurements])for k in (2,3,4)]
    write(L3/'第三层汇总.json',dict(stats=stats,outline=modes,fit=scores,perBoard=bands,perProject=band(grouped),overlap=two))
    write(L3/'分组证据.json',dict(comparisons=cases,projection=measurements))
    doc=['# 同一原理图分区到了板上，还会聚在一起吗',
        f"有原理图框映射的 {stat['withZones']} 份 PCB 中，共 {stat['zones']} 组有证据的板上实例集合。{stat['mixedZones']} 组同时出现在两面。优先在相邻空间给功能块留预算，再看接口的机械要求、真实引脚和回流是否要求分开。",
        f"在 {len(cases)} 份可作对照的 PCB 上，有 {sum(a['ratio']<1 for a in cases)} 份的同框距离中位数与跨框距离中位数之比小于 1。每板一票，中位比值为 {f(r[2])}，中间一半落在 {f(r[1])}～{f(r[3])}。先按工程汇总，{len(grouped)} 个工程的中位比值为 {f(statistics.median(grouped))}。",
        '先选板框直接闭合、未见开启拼板且没有框外实例锚点的 PCB。仅保留有第一层图板脚支持、在本板只归一框的位号。同一原理图页至少有两框，每框至少三件。算每对实例锚点的欧氏距离，顶底面统一投影。同框与跨框分别取中位数，前者除以后者。多页时每板取各页比值中位数。距离不代表引脚、走线或回流长度，不能把相同投影认作互不干涉。',
        f"另取相同板框与拼板条件下有双面位号的 {len(measurements)} 份板。按各板顶、底的封装矩形并集在板框内占比计算，中位数分别为 {pc(two[0][2])}、{pc(two[1][2])}。两面投影交叠占板面积的中位数为 {pc(two[2][2])}。请把重叠处优先列入穿板、工具与高度核对，不能按剩余百分比决定能再塞多少器件。",
        '## 按类别核对',
        '框跨面仅统计匹配到框的部分。“对照板”是能计算同框与跨框距离比的文档数。数量小的类别只适合查案例。样板有同源版本，未按设计家族去重。']
    table=['|类别|工程|有位号板|双面板|框跨面 / 框|对照板|中位比|','|---|---|---|---|---|---|---|']
    for g in categories:
        v=stats[g];table.append(f"|{md(g)}|{v['projects']}|{v['withRefs']}|{v['both']}|{v['mixedZones']} / {v['zones']}|{len(trials[g])}|{med(bands.get(g))}|")
    doc.append('\n'.join(table))
    doc.append('## 从强到弱各查一例\n\n'+'\n'.join(f"- {a['no']:03} {a['code']}　比值 {f(a['ratio'])}。回查 "+brief((t['page']+' 同框 '+med(t['within'])+' mil，跨框 '+med(t['between'])+' mil'for t in a['pages']))+'。' for a in [min(cases,key=lambda a:a['ratio']),min(cases,key=lambda a:abs(a['ratio']-r[2])),max(cases,key=lambda a:a['ratio'])]))
    doc.append('详见[分组证据](分组证据.json)和[逐工程卡](第三层目录.md)。within、between 各列为器件对数、下四分位、中位、上四分位，单位 mil。')
    put(L3/'分组比较.md','\n\n'.join(doc)+'\n')
    print(stat,modes,r,len(grouped),two)
def html():
    put(L3/'空间对照.html',(HERE/'space_atlas.html').read_text('utf-8-sig').replace('/*data*/[]',js(read(L3/'图册索引.json'))))
if __name__=='__main__':
    if '--html' not in sys.argv:build()
    if (HERE/'space_atlas.html').exists():html()
