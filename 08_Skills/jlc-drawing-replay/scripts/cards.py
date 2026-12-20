"""为每一张图、每一块板生成可检查的研读步骤。"""
import statistics
from replay import load
from model import *
from urllib.parse import quote
HOME=OUT/'逐页研读'
def clean(s):
    return str(s).replace('\n',' ').replace('\r',' ').replace('|','／').replace('<','〈').replace('>','〉').replace('`','′').replace('[','【').replace(']','】')
def cols(s):return '、'.join(str(v) for v in s)
def unit(q):return 'mil' if q['type']=='PCB' else '原图单位'
def spot(r):return f"{clean(r[0])} ({r[2]}, {r[3]})，角度 {r[4]}"+(f"，层 {r[5]}" if r[5]!=None else '')
def matches(page,pages):
    m=page['measure']
    count=Counter(p[0] for p in m['parts'])
    out=[]
    for q in pages:
        if q['type']==page['type'] or not page.get('board') or page['board']!=q.get('board'):continue
        other={r[0]:r for r in q['measure']['parts']}
        cnt=Counter(r[0] for r in q['measure']['parts'])
        pairs=[]
        for p in m['parts']:
            b=other.get(p[0])
            if not b or not p[7] or p[7]!=b[7] or count[p[0]]!=1 or cnt[p[0]]!=1:continue
            if p[9] and b[9] and p[9]!=b[9]:continue
            pairs.append([p,b])
        if pairs:out.append((q['code'],pairs))
    return sorted(out,key=lambda a:-len(a[1]))
def section(d,q,pages):
    m=q['measure'];cnt=q['active'];code=q['code'];n=d['no'];board=q['type']=='PCB'
    lines=[f"## {code}　{clean(q.get('boardTitle') or '未确认板组')} · {clean(q.get('title'))}",'',
        f"文档 `{q['uuid']}`，板组 `{q.get('board') or 'UNKNOWN'}`。原记录第 {q['first']}–{q['last']} 行。单位为{unit(q)}。",'']
    add=lambda s:lines.append('- '+s)
    add(f"先找 {len(m['parts'])} 个有位号实例。锚点范围 {m['anchors'] or '未知'}。此范围不含文字外沿或板框。")
    if not m['parts']:add('本页无带位号的器件。先分清图框、机械附件、未装板与资料缺失。不可当作布件范例。')
    notes=[i for i in m['notes'] if i[-1] and i[-1]!='None']
    baselines=Counter((t[1],t[3]) for t in notes if num(t[3]))
    if baselines:
        (la,y),k=baselines.most_common(1)[0]
        texts=[t for t in notes if t[1]==la and t[3]==y]
        add(f"核对独立文字。Y={y}"+(f"、层 {la}" if board else '')+f" 有 {k} 个文字锚点。沿 X 检查对齐和留白，例如 "+'，'.join(f"“{clean(t[-1][:24])}” @ {t[2]}" for t in sorted(texts,key=lambda t:t[2] or 0)[:4])+'。逐条核字号、原点、字框和可见性。')
    if m['offsets']:
        key,x,y,angle,k=m['offsets'][0]
        add(f"检查相对文字位置。{key} 有 {k} 处相对器件偏移 ({x}, {y})，原角度字段 {angle}。另核镜像和隐藏属性，切勿全局套偏移。")
    if m['arrays']:
        for a in m['arrays'][:3]:
            fixed='Y' if a['vary']=='X' else 'X'
            add(f"对照等距组 {clean(cols(a['refs'][:10]))}"+(f" 等 {len(a['refs'])} 件" if len(a['refs'])>10 else '')+
                f"。{fixed}≈{a['fixed']}，{a['vary']} 从 {a['start']} 起，步距约 {a['pitch']}。先检首末间距与中段例外，再核是否同功能。")
    elif m['parts']:add('未找到三件连续等距组。先以 '+spot(m['parts'][0])+' 为定位点，查相邻同功能件和引脚方向。不要强凑一排。')
    if not board:
        add(f"追原理图连线。WIRE {cnt.get('WIRE',0)} 组，LINE 分类 {dict(m['directions'])}。按 lineGroup 找 WIRE 和 NET 属性，核分支端点、跨页去向与交叉点。点状段另查。")
    else:
        add(f"先核板框和禁布，再追铜直线 {dict(m['directions'])}。ARC {cnt.get('ARC',0)} 条含非铜图形，POUR {cnt.get('POUR',0)} 处，POURED {cnt.get('POURED',0)} 条。逐网核层、过孔、回流和实际铺铜。")
        if m['widths']:
            la,w,k,l=max(m['widths'],key=lambda x:x[3])
            add(f"按累计直线长度找主档。层 {la} 宽 {w} mil，有 {k} 段、约 {l} mil。另查变宽处、转角与焊盘入口，不能将其当成制造下限。")
        if m['vias']:
            drill,diam,typ,k=m['vias'][0]
            add(f"常见过孔记录为 {typ}，孔径 {drill}、外径 {diam} mil，{k} 条。检查重合、层对、盖油和焊盘孔。")
    links=matches(q,pages)
    if links:
        other,pairs=links[0]
        pref=m['arrays'][0]['refs'] if m['arrays'] else []
        p,b=next(((r,t) for r,t in pairs if r[0] in pref),pairs[0])
        s,pcb=(other,code) if board else (code,other)
        add(f"同组配对候选 "+'、'.join(f"{c} 有 {len(a)} 对" for c,a in links)+
            f"。抽查 {spot(p)} → {other} 的 {spot(b)}。核对 Unique ID、焊盘号和网络。")
        if re.fullmatch(r'[\w.]+',p[0]):add(f"运行 `pair {n} {s} {pcb} {p[0]}` 和 `detail {n} {code} --ref {p[0]}`。")
    elif m['parts']:add('没有找到能直接用板组、位号和 Unique ID 配对的另一面。核实多单元、变体和未装件。')
    nets=[(k,v.get('LINE',0)) for k,v in m['network'].items() if re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*',k) and v.get('LINE',0)]
    if nets:
        k,a=max(nets,key=lambda x:x[1]);add(f"追线示例 `detail {n} {code} --net {k}`。显式关联 {a} 个 LINE，另核未命名段。")
    add(f"整份文档 `detail {n} {code} --history`。原始类型及数量见同编号工程档案。")
    return '\n'.join(lines)+'\n'
def card(d):
    pages=[q for q in d['docs'] if 'measure' in q]
    folder=HOME/d['group']
    file=folder/f"{d['no']:03}.md"
    if not file.resolve().is_relative_to(HOME):raise ValueError(file)
    folder.mkdir(exist_ok=True,parents=True)
    lines=[f"# {d['no']:03}　{clean(d['name'])}",
           f"源包 SHA-256 `{d['sourceSHA']}`。以下为源坐标。页码经文档 ID 对照。工程里的文字只作样本。",
           "命令前加 `python -X utf8 08_Skills/jlc-drawing-replay/scripts/study.py`。先核板组，再量文字与阵列。只把同功能、同约束的做法用到新设计。",
           f"共 {d['records']} 条原始记录，{len(d['docs'])} 段文档。类型分布 `{d['counts']}`。"]
    if not pages:lines.append('没有 SCH_PAGE 或 PCB。仅查库和现存附件，不作图板布局依据。')
    for q in sorted(pages,key=lambda q:(q['type']=='PCB',q['code'])):lines.append(section(d,q,pages))
    file.write_text('\n\n'.join(lines)+'\n','utf8')
    return file
def generate():
    entries=read(OUT/'目录.json')
    report={r['no']:r for r in read(OUT/'全量复现核验.json')}
    notes=['# 嘉立创原理图与 PCB 研读目录','','有源包的编号均有独立档案。原记录含图纸、库、字体和配置。图板数量按文档计，含空页。PASS 仅指包内成员回读一致。','','[执行入口](../../08_Skills/jlc-drawing-replay/SKILL.md) · [画法实验](../../08_Skills/jlc-drawing-replay/references/画法实验.md) · [全量核验](全量复现核验.json)','']
    totals=Counter();hist=defaultdict(list);types=Counter();arr=Counter()
    for group in dict.fromkeys(e['group'] for e in entries):
        notes.extend(['## '+group,'','|编号|工程|原理图|PCB|等距候选组|包内校验|','|---|---|---:|---:|---:|---|'])
        for e in [x for x in entries if x['group']==group]:
            n=e['no']
            if e['state'] in ('MISSING','ERROR'):
                notes.append(f"|{n}|`{e['uid']}` 暂无可读包|未知|未知|未知|{e['state']}|");continue
            d=load(n);p=card(d);r=report.get(n,{})
            if r.get('sourceSHA')!=d['sourceSHA']:raise ValueError(n)
            notes.append(f"|[{n:03}]({quote(p.relative_to(OUT).as_posix())})|{clean(e['name'])}"+(' （无可研读位号）' if e['state']!='INDEXED' else '')+
                         f"|{e['sch']}|{e['pcb']}|{e['arrays']}|{r['state']}|")
            for q in d['docs']:
                if 'measure' not in q:continue
                s=q['type']=='SCH_PAGE';m=q['measure'];c=m['directions'];den=sum(c.values())-c.get('点',0)
                types.update(q['active'])
                if den:hist['S正交' if s else 'B正交及45'].append((den-c.get('其他',0)-(c.get('45°',0) if s else 0))/den)
                if m['parts']:
                    arr[q['type']]+=1
                    if m['arrays']:arr[q['type']+'含阵列']+=1
            totals.update({k:v for k,v in e.items() if isinstance(v,int) and k!='no'})
        notes.append('')
    (OUT/'研读目录.md').write_text('\n'.join(notes),'utf8')
    stats=dict(totals=totals,active=types,docs=arr,shares={k:[len(v),statistics.median(v),sum(i==1 for i in v)] for k,v in hist.items()})
    write(OUT/'全库量测.json',stats);print(totals,arr,stats['shares'])
if __name__=='__main__':generate()
