from route import *
from compose_cards import js,md,brief
from urllib.parse import quote
HERE=Path(__file__).resolve().parent
def save(p,s):
    require(p.resolve().is_relative_to(L5.resolve()),p)
    p.parent.mkdir(exist_ok=True,parents=True)
    temp=p.with_suffix('.part');temp.write_text(s,'utf8');temp.replace(p)
QUEST={
1:'查 C10、D1 和 U5。分别标出信号接入和反馈的端点。通孔脚不按单面脚心计。',
3:'从比较器输入观察传感器与阻容支路，按网络和脚号分清相邻通道。',
6:'从 L2.1 按原行倒读到 U8.9。对照 GND 上铜线与铺铜的数量差异。',
14:'找出两个孔位，在每个点记录接入层与离开层。只有一层触孔时另查平面。',
17:'分别标注插座、芯片和支路元件。不要把 CEC 的走法套给其他视频线。',
20:'同一 D10 出现不同脚，先看保护器件的接入方式，再判断哪段属于转换器一侧。',
25:'分别列出排线端、上拉与主控的出线，解释哪些孔位仍缺另一面证据。',
35:'对照 UART 的两端脚序，标出由直出转为斜段的位置。不能只靠 RX 名字推方向。',
36:'电阻备选支路要分开记录。检查同网孔是否处于进入分支前或之后。',
41:'把 A7、B7 当两个触点记录，在汇合处找原行。不能拿整网铜长做差分长度。',
60:'依次圈出导线端点与孔心共点的位置，另列返回端待核部分。',
72:'先看主控再看排针。记录是否有偏心引线和没有中心命中的脚。',
106:'先处理极性和命名的疑点，再标层与支路。只观察几何，不签收高速性能。',
121:'对照两端装配面和两个过孔所在位置，核对是否真有两次换层。',
139:'先分开连接器、上拉、芯片焊盘，核对走线是否共用同一段再分支。',
159:'对照两端与转角，另看同接口其他网是否同层。保留时序专项。',
164:'将接口出线宽度和控制器端宽度分开记录，找是否存在过渡点。',
170:'核对同名使能网和控制条件，检查孔到孔之间的实际铜段。',
174:'观察选择信号退出器件时的第一个拐点，不把它当作数据总线模板。',
190:'从上拉支路查主控端，区分分支与仅仅投影交叉。',
10003:'查驱动端、控制端和 R40，列参考地候选，不能跨域拼接返回路径。',
20022:'从缓冲前端分离选配电阻，找转角、分支和过孔。不能越过缓冲器按同网统计。'}
def stats5(v):
    return f"{len(v['tracks'])} 段，{len(v['vias'])} 孔，定位脚 {len(v['pads'])}，铜线中心线合计 {v['length']:.3f} mil"
def sample(b,targets):
    ns=b['nets'];keys=[]
    for name in targets+['SCL','SDA','NRST','OSC_IN','OSC_OUT','OSC32_IN','OSC32_OUT','3V3','GND','+5V','TYPEC_VBUS_EN','$1N1391']:
        if name in ns:keys.append(name)
    for typ in ('变宽节点','转45','分支候选','接弧','多层触孔','同面偏心'):
        choices=[k for k,v in ns.items()if k and v['counts'].get(typ)]
        if choices:keys.append(min(choices,key=lambda k:abs(len(ns[k]['tracks'])-8)))
    keys+=sorted((k for k,v in ns.items()if k and v['tracks']),key=lambda k:(-min(2,len(ns[k]['pads'])),abs(len(ns[k]['tracks'])-6)))[:3]
    return list(dict.fromkeys(keys))
def build():
    cases={x['no']:x for x in read(HERE.parent/'references/第一层案例.json')}
    menu=[];idx=defaultdict(list);qa=['# 22 类手工布线练习','先用[对照图](逐网对照.html)看原行，按问题写下自己的观察，再对照板卡数据。层 1 顶面，2 底面。单位 mil。下文合计包括全部支路。']
    summary=defaultdict(Counter);split=Counter();allst=Counter();boards=0
    for item in read(OUT/'目录.json'):
        n=item['no'];g=item['group'];code=f'{n:03}'
        if item['state']=='MISSING':idx[g].append(f'- {code} 缺包 UNKNOWN');continue
        v=read(file5(n));src=load(n);require(v['sourceSHA']==src['sourceSHA'],'版本')
        allst.update(v['stats']);summary[g].update(v['stats']);rel=f'逐工程/{g}/{code}.md';url=quote(rel,safe='/')
        s=v['stats'];idx[g].append(f"- [{code} {md(v['name'])}]({url})　{len(v['boards'])} 板，{s.get('有线网',0)} 条有名带线网。")
        doc=[f"# {code}　{md(v['name'])}",f"工程 `{v['uid']}`　摘要 `{v['sourceSHA']}`",
             f"[目录](../../第五层目录.md) · [逐网证据](../../逐网证据/{code}.json) · [图册](../../逐网对照.html#{n}) · [口径](../../核验与边界.md)",
             '仅摘录部分网络。逐网证据覆盖全部有效铜层 LINE、ARC 和 VIA。中心线合计含支路，不能当作两脚间长度。']
        if not v['boards']:doc.append('无 PCB 文档。')
        asked=False
        for b in v['boards']:
            ns=b['nets'];t=b['stats'];c=b['code'];boards+=1
            doc.append(f"## {c}　{md(b['boardTitle'])}\n\n文档 `{b['uuid']}`　板组 `{b['board'] or 'UNKNOWN'}`。铜线 {t.get('LINE',0)}，弧 {t.get('ARC',0)}，孔 {t.get('VIA',0)}，POUR {t.get('POUR',0)}。")
            if not t['有线板']:doc.append('本板未见铜层直线与弧，保留铺铜、孔与焊盘等其他证据。')
            keys=sample(b,cases.get(n,{}).get('nets',[]))
            for name,a in ns.items():
                occ={(p[3],*p[4])for p in a['pads']}
                holes={tuple(p[2:4])for p in a['vias']}
                for l,x,y,typ,angle,rows,ch in a['nodes']:
                    if typ in ('转45','转90'):
                        split[typ+('脚心或孔' if (l,x,y)in occ or (x,y)in holes else '其余')]+=1
            for name in keys:
                a=ns[name];desc=stats5(a)
                hits=brief((md(p[1])+'.'+md(p[2])+' '+('中心 '+str(p[8]) if p[8]else '偏心 '+str(p[9])if p[9]else '待核')for p in a['pads']),4)
                nodes=brief((f"{v[3]} 层{v[0]} ({v[1]}, {v[2]}) 行 "+'/'.join(map(str,v[5]))+(' 变宽'if v[6]else '')for v in a['nodes']),4)
                holes=brief((f"行 {v[0]} 层 {v[8]}"for v in a['vias']),3)
                doc.append(f"### {md(name)}\n\n{desc}。脚与原行　{hits}。\n\n节点　{nodes}。过孔与同心端点层　{holes}。")
                menu.append([n,c,name,a['tracks'],a['vias'],a['pads'],a['length'],len([p for p in a['areas']if p[1]=='POUR']),rel,a['extra']])
                if n in cases and name in cases[n]['nets']and not asked:
                    qa.extend([f"## {md(g)}　[{code} {c}]({url})　{md(name)}",QUEST[n],desc+'。'+hits+'。',nodes+'。过孔　'+holes+'。'])
                    asked=True
        save(L5/rel,'\n\n'.join(doc)+'\n')
    require(len(qa)==90,'练习数')
    title=['# 第五层　手工布线','[执行手册](../../../08_Skills/jlc-drawing-replay/references/第五层手工布线.md) · [交互对照](逐网对照.html) · [分类练习](分类练习.md) · [核验与边界](核验与边界.md)']
    for g,ls in idx.items():title+=['## '+md(g),'\n'.join(ls)]
    save(L5/'第五层目录.md','\n\n'.join(title));save(L5/'分类练习.md','\n\n'.join(qa))
    write(L5/'汇总.json',dict(all=allst,groups=summary,nodes=split,samples=len(menu)))
    write(L5/'图册索引.json',menu)
    print(boards,len(menu),split)
def render():
    save(L5/'逐网对照.html',(HERE/'route_view.html').read_text('utf-8-sig').replace('/*data*/[]',js(read(L5/'图册索引.json'))))
if __name__=='__main__':
    if '--html'not in sys.argv:build()
    if (HERE/'route_view.html').exists():render()
