from visual import *
from compose_cards import md,js,escape,quote
def save6(p,t):
    require(p.resolve().is_relative_to(L6.resolve()),p)
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.part');tmp.write_text(t,encoding='utf8');tmp.replace(p)
def pick(m):
    return next((g for role in ['独立文字','位号','属性'] for g in m['align']if g['role']==role and min(g['gaps'])>0),None)
def lesson(g,n,d):
    if not g:return '缺少三个不同位置的同式锚点。单独查原行，不能推出重复节奏。'
    rows=g['rows'][:4];args=' '.join(map(str,rows))
    gap=g['gaps'][:len(rows)-1]
    return f"`python -B -X utf8 08_Skills/jlc-drawing-replay/scripts/visual.py check {n} {d['code']} {args} --axis {g['axis']}`　核对{g['role']} {g['axis']} = {g['c']}，间隔 {gap}。"+('等距，先查是否真为同类单元再复用。'if len(set(gap))==1 else '只借共轴，按功能分组保留间隔差。')
def alternate(group):
    if group=='加热与超声工具训练集':
        return '[006　B01 底面](图册/006.html#B01-9218)　没有同式共轴组三点。运行 `python -B -X utf8 08_Skills/jlc-drawing-replay/scripts/visual.py row 6 B01 9218`，再将行号换成 9219、9234。比较版本和标识的字号 78.7402、120。说明为什么 H1 即使有坐标也不能参与可见文字排版。'
    if group=='可穿戴设备训练集':
        return '[032　B01](图册/032.html#B01-14692) 与 [B02](图册/032.html#B02-16477)　没有同式共轴组三点。运行 `python -B -X utf8 08_Skills/jlc-drawing-replay/scripts/visual.py row 32 B01 14692`，换成 B02 16477。两个版本标识 V2.4 字号均为 80，距最近重建边分别为 287.7057、163.5433 mil。再查 B01 的 14694 行 3V3，比较字号和邻件，不从版本文字推导接口位置。'
    return 'B 无可用共轴练习，查单个锚点。'
def build():
    template=Path(__file__).with_name('visual_view.html').read_text('utf-8-sig')
    cat=read(OUT/'目录.json');groups=defaultdict(list);stats=Counter();distros=defaultdict(Counter);pages=[];cards=['# 第六层 · 文字与留白','[打开图册](视觉对照.html) · [分类练习](分类练习.md) · [核验边界](核验与边界.md)','10001、10008 缺包。079 没有图板文档。']
    for it in cat:
        if it['state']=='MISSING':continue
        n=it['no'];v=read(f6(n));ms=read(mfile(n));name=v['name'];group=v['group'];no=f'{n:03}';stats.update(v['stats'])
        html='图册/'+no+'.html';path='逐工程/'+group+'/'+no+'.md'
        view=read(L6/'图册数据'/(no+'.json'));save6(L6/html,template.replace('/*DATA*/null',js(view)))
        doc=['# '+no+'　'+md(name),f"工程 `{v['uid']}`　SHA256 `{v['sourceSHA']}`",f'[返回目录](../../第六层目录.md) · [图册](../../{html}) · [文字](../../图文证据/{no}.json) · [量测](../../排版量测/{no}.json)','只测开启、有坐标且非空的文字。按原行定位，图纸原单位与板上 mil 分开。']
        if not v['docs']:doc.append('没有图板文档，UNKNOWN。')
        choices=[]
        for d,m in zip(v['docs'],ms['docs'],strict=True):
            require(d['uuid']==m['uuid'],'文档')
            code=d['code'];side=code[0];g=pick(m);labels={a['line']:a for a in d['labels']}
            stats[side+'可量测']+=m['count'];stats[side+'有共轴候选']+=int(bool(m['align']));stats[side+'有重复偏移']+=int(bool(m['repeat']));stats['弧跳过']+=len(m['skipped'])
            for a in labels.values():
                if a['show']and a['placed']and caption(a).strip():
                    prefix=side+a['role']
                    for key,val in [('字号',a.get('fontSize')),('角度',angle6(a)),('层',a['layer']),('笔宽',a.get('strokeWidth'))]:distros[prefix+key][str(val)]+=1
            if side=='B':
                stats['关闭位号且无开启位号的板']+=int(bool(d['stats'].get('板关闭位号'))and not d['stats'].get('板开启位号'))
                stats['双面文字板']+=int({a['layer'] for a in labels.values()if a['show']and a['placed']and caption(a).strip()}=={3,4})
            link=html+'#'+code+('-'+str(g['rows'][0])if g else '')
            doc.extend([f"## [{code}　{md(d.get('title'))}](../../{link})",f"板组 `{d.get('board')}`　文档 `{d['uuid']}`　原行 {d['first']}～{d['last']}",'　'.join(f'{k} {c}'for k,c in d['stats'].items())+f"　可量测 {m['count']}　共轴候选 {len(m['align'])}　重复偏移 {len(m['repeat'])}",lesson(g,n,d)])
            if g:
                choices.append((g['role']=='独立文字',side,lesson(g,n,d),link))
                rows=g['rows'][:4];doc.append('原行 | 文字节选 | 层 | 锚点 | 字号 / 笔宽 | 角度 | 最近参照（距离、行或环序）\n---|---|---|---|---|---|---')
                table=[]
                for k in rows:
                    a=labels[k];table.append(f"{k} | {md(caption(a)[:44])} | {a['layer']} | {a['x']}, {a['y']} | {a.get('fontSize')} / {a.get('strokeWidth')} | {angle6(a)} | {md(m['near'].get(str(k)))}")
                doc[-1]+='\n'+'\n'.join(table)
            if m['repeat']:doc.append('同式位号重复偏移候选，原行 '+str(m['repeat'][0][:8])+'，相对父件 '+str(labels[m['repeat'][0][0]]['offset'])+'。按器件朝向与邻件逐个复查。')
        save6(L6/path,'\n\n'.join(doc)+'\n')
        groups[group].append((no,name,path,html,choices))
    qa=['# 22 类排版练习','先看同类两个不同工程，再找一张不同功能或不同间距的反例。图、板题独立选取，不表示互配。每题先遮住答案，按位置顺序抄出文字、比较差分，再运行命令。']
    for group,items in sorted(groups.items()):
        cards.append('## '+md(group));qa.append('## '+md(group));used=set()
        for no,name,path,html,choices in items:
            cards.append(f'[{no}　{md(name)}]({quote(path)}) · [图册]({html})')
            pages.append(f'<a href="{html}"><small>{escape(group)}　/　{no}</small><br>{escape(name)}</a>')
        for side in 'SB':
            opts=[(no,c)for no,name,path,html,cs in items for c in cs if c[1]==side]
            if not opts:qa.append(alternate(group) if side=='B' else 'S 无可用共轴练习。');continue
            no,c=max(opts,key=lambda p:(p[0] not in used,p[1][0]));used.add(no)
            qa.append(f'[{no}　{side} 样板]({c[3]})　'+c[2])
    save6(L6/'第六层目录.md','\n\n'.join(cards));save6(L6/'分类练习.md','\n\n'.join(qa))
    save6(L6/'视觉对照.html','''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>06 · 文字与留白</title><style>body{margin:4% 7%;background:#f7f6f1;color:#173a3d;font:16px/1.6 system-ui}main{display:grid;grid-template-columns:repeat(auto-fill,minmax(255px,1fr));gap:12px}a,input{background:white;padding:15px;border:1px solid #d6ddd6;border-radius:8px;text-decoration:none;color:inherit;overflow-wrap:anywhere}a:hover{border-color:#097768}small{color:#087975}input{width:85%;margin-bottom:20px;font:inherit}</style><h1>06　文字与留白</h1><p>先看 006 的题注和位号，再比较 20004 与 20005 的接口间距。079 无图板文档。10001、10008 缺包。</p><input placeholder="编号、分类或工程名" oninput="for(let a of document.links)a.hidden=!a.textContent.toLowerCase().includes(this.value.toLowerCase())"><main>'''+''.join(pages)+'</main></html>')
    write(L6/'汇总.json',dict(stats=stats,distributions=distros));print(stats)
if __name__=='__main__':build()
