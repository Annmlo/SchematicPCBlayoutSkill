"""Measure contrasts within and across classes. No inferred electrical direction."""
from compose_cards import *
def quant(xs):
    if not xs:return None
    ys=sorted(xs)
    return [len(xs),*[round(ys[round((len(ys)-1)*i)],4) for i in (.25,.5,.75)]]
def bands(a):return f'{a[2]:g} ({a[1]:g}～{a[3]:g}，{a[0]})' if a else '—'
def features(p,q):
    ct=Counter();samples=defaultdict(list);bs={b['line']:b for b in q['boxes']};owner={i:b['line']for b in q['boxes']for i in b['ids']}
    # Distinguish a gap between drawn rectangles from the interval between used extents.
    for a,b,axis,g in q['lanes']:
        j='XY'.index(axis);l,r=sorted((bs[a],bs[b]),key=lambda x:x['box'][j])
        if l['used'] and r['used']:
            samples['框缝'].append(g)
            samples['内容间距'].append(delta(r['used'][j],l['used'][j+2]))
    for r in q['runs']:
        if r['ratio']:samples['节距比'].append(r['ratio'])
    if q['groundBottom']:ct['地符共底页']+=1
    if q['groundCount']>=2:ct['多地符页']+=1
    ct['有框页' if q['zones'] else '无框页']+=1
    if q['rowAxes']:ct['有框有列' if q['zones'] else '无框有列']+=1
    if any(len(set(r['steps']))>1 for r in q['rowAxes']):ct['有变距序列页']+=1
    grid=defaultdict(list)
    for name,v in q['nets'].items():
        for i,k,ax,g in v['stubs']:samples[ax+'单段'].append(g)
        # One vote per page and explicit net name. Exclude partially unassigned or ambiguous groupings.
        if len(v['pins'])>=2 and all(i in owner for i,_,_,_ in v['pins']):
            scope='跨框' if len(v['zones'])>1 else '同框'
            ct[scope]+=1
            if len(v['labels'])>=2:ct[scope+'多标签']+=1
        if len(v['stubs'])==1 and len(v['labels'])==1:
            gid,k,ax,g=v['stubs'][0];_,_,x,y,a=v['labels'][0]
            grid[ax,x if ax=='H' else y,a].append((y if ax=='H' else x,g))
    for values in grid.values():
        vs=sorted(values)
        for (x,w),(y,h) in zip(vs,vs[1:]):
            if 0<y-x<=20:
                ct['邻标签对']+=1
                if w==h:ct['邻标签等长']+=1
    ct['页']+=1
    return ct,samples
def analyze():
    sections=defaultdict(Counter);values=defaultdict(lambda:defaultdict(list));records=[]
    for n,g,_,_,_ in read(L2/'图册索引.json'):
        d,q=project(n);tally=Counter();sam=defaultdict(list)
        for p,v in zip(d['pages'],q['pages']):
            if not p['components']:continue
            c,s=features(p,v);tally.update(c)
            for k,x in s.items():sam[k].extend(x)
        if not tally:continue
        tally['工程']=1
        for name in ('跨框','同框','邻标签对','无框页','有框页'):
            if tally[name]:tally[name+'工程']=1
        records.append(dict(no=n,group=g,counts=tally,quantiles={k:quant(v) for k,v in sam.items()}))
        for group in (g,'总计'):
            sections[group].update(tally)
            for k,v in sam.items():
                values[group][k].extend(v)
                values[group]['工程中位'+k].append(statistics.median(v))
    result={k:dict(counts=c,quantiles={s:quant(t) for s,t in values[k].items()}) for k,c in sections.items()}
    write(L2/'分类比较.json',dict(summary=result,projects=records))
    def pair(c,a,b):
        return f'{c[a]}/{c[b]}（{100*c[a]/c[b]:.1f}%）' if c[b] else '—'
    c=sections['总计'];z=result['总计']['quantiles']
    txt=['# 同一手法，换一类图还适用吗',
         '只计有位号的页。每个项目保留版本原貌。表格中的分位数按排序后最近的序号取样，括号内为下四分位～上四分位及样本数。工程中位再汇总时，每个有该项数据的工程一票。可按[分类比较数据](分类比较.json)查每个工程。',
         '## 带着五个问题读图',
         f"1. **不画框怎么分组？** 无归属框的页中，{pair(c,'无框有列','无框页')} 仍能找出至少三处同前缀位号锚点共行或共列。有框页该比例为 {pair(c,'有框有列','有框页')}。全体中 {c['有变距序列页']} 页至少有一组相邻距离不全相等。先固定可读列，再让支路决定各行高度。共线只作提示。",
         f"2. **两框隔多远才有用？** 相向框边缝 {bands(z['框缝'])}，同一批框沿该轴的器件含脚投影间距 {bands(z['内容间距'])}。画框线时看前者，安排线路和文字时再查后者。投影未扣文字和走线，负值表示轴向投影有重叠。",
         f"3. **等距排是不是统一一个数？** 锚点节距除以排列方向上的本体宽或高的中位数，得到无量纲比值 {bands(z['节距比'])}。按工程中位再汇总为 {bands(z['工程中位节距比'])}。只纳入每个成员本体都可测的等距段。间距应随符号、朝向、文字和支路调整。",
         f"4. **标签该怎样成组？** 在原生单位中，水平带可见标签的单段线长 {bands(z['H单段'])}，垂直为 {bands(z['V单段'])}。同页同轴、标签同列或同行、旋转相同的相邻候选，长度相同比例为 {pair(c,'邻标签等长','邻标签对')}。观察窗口限定相邻距离大于 0 且不超过 20，每个网名恰有一个标签一个单段。核实功能后可共用出线长度，窗口不是新图阈值。",
         f"5. **隔着模块怎么读？** 按页和明确网名计，至少两个图上脚都能归框且没有未归框脚时，跨框候选出现两个及以上可见 NET 标签的比例为 {pair(c,'跨框多标签','跨框')}，同框为 {pair(c,'同框多标签','同框')}。先对有跨框关系的信号尝试成对路标，再用器件脚与作用域核实。统计包含电源、地、同名端口，不能据此判断连通性。",
         f"另查地符号。至少两个参考地候选的页中，有至少两处库图形共底的比例为 {pair(c,'地符共底页','多地符页')}。共底可发生在任意两处，不能理解为整页统一基线或同一地网。",
         '## 分类对照',
         '同一格内工程数和页数独立统计。列指共行或共列。框缝和内容间距均为源图数值，跨图幅先校准。缺证的格子用横线表示。']
    table=['|分类|工程 / 页|无框有列 / 无框页|框缝|内容间距|节距比|水平单段|邻标签等长 / 对|','|---|---|---|---|---|---|---|---|']
    for k,c in sections.items():
        if k=='总计':continue
        r=result[k]['quantiles']
        table.append(f"|{md(k)}|{c['工程']} / {c['页']}|{pair(c,'无框有列','无框页')}|"+'|'.join(bands(r.get(n))for n in ['框缝','内容间距','节距比','H单段'])+'|'+pair(c,'邻标签等长','邻标签对')+'|')
    txt.extend(['\n'.join(table),'样本按当前工程版本计，可包含同源变体，且各类大小不等。不能从出现次数推出审美好坏。按[22 类练习](22类构图练习.md)找对应对象，在[图册](构图对照.html)检查后，再用[手册](../../../08_Skills/jlc-drawing-replay/references/第二层原理图构图.md)试排。'])
    save(L2/'分类比较.md','\n\n'.join(txt)+'\n')
    print(result['总计'])
if __name__=='__main__':analyze()
