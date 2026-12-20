"""Reproducible per-page teaching cards, category exercises and local-only atlas."""
from compose import *
from urllib.parse import quote
from html import escape
HERE=Path(__file__).resolve().parent
REF=HERE.parent/'references'
def save(file,s):
    require(file.resolve().is_relative_to(L2.resolve()),file)
    file.parent.mkdir(parents=True,exist_ok=True)
    q=file.with_suffix(file.suffix+'.part')
    q.write_text(s,encoding='utf8')
    q.replace(file)
def js(obj):return json.dumps(obj,separators=(',',':'),ensure_ascii=False,allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026').replace('\u2028','\\u2028').replace('\u2029','\\u2029')
def md(s):
    t=' '.join(str(s or '').split())
    return ''.join(('\\'+c if c in '\\[]()*_`|!#~' else escape(c)) for c in t)
def f(n):return f'{n:g}' if num(n) else 'UNKNOWN'
def coord(v):return ' / '.join(f(x) for x in v) if v else 'UNKNOWN'
def proj(v):return v[:50]+('…' if len(v)>50 else '')
def cardfile(no,group):return Path('逐工程')/group/f'{no:03}.md'
def refmap(p):
    cnt=Counter(c['ref'] for c in p['components'])
    return {c['id']:md(c['ref'])+('·'+md(c['id']) if cnt[c['ref']]>1 else '') for c in p['components']}
def brief(vs,limit=6):
    vs=list(vs)
    return '、'.join(vs[:limit])+(' 等 '+str(len(vs))+' 项' if len(vs)>limit else '') if vs else '无'
def flip(ax):return 'Y' if ax=='X' else 'X'
def teach(p,q):
    out=[];refs=refmap(p)
    if not refs:return '无位号，原有文本、图纸与线条供定位，器件分组 UNKNOWN。'
    if not q['inner']:out.append('先核图框尺寸和可用区。')
    if not q['titleBlock']:out.append('图签未定位，先在原图圈定禁区。')
    if q['zones']:
        z=max(q['boxes'],key=lambda x:len(x['ids']))
        out.append(f"先追框行 {z['line']} 的 {len(z['ids'])} 个锚点。")
        if q['ungrouped']:out.append('留在框外的对象要单独归属。')
    else:out.append('没有可归属的矩形框，先从器件脚、同列主体和标签恢复阅读顺序。')
    if q['runs']:
        r=q['runs'][0];state=(r['bus'] or {}).get('state')
        out.append(f"以 {refs[r['ids'][0]]} 为首件，沿 {r['axis']} 复排 {len(r['ids'])} 件，源节距 {f(r['pitch'])}。")
        out.append('先回读两侧逐脚网名，再考虑相似画法。' if state=='PAIRED' else '这组只借间距，禁套双母线。')
    elif q['rowAxes']:
        r=q['rowAxes'][0];out.append(f"观察 {refs[r['ids'][0]]} 所在{flip(r['axis'])}={f(r['fixed'])} 的序列，逐段容纳支路。")
    if q['otherPages']:
        n=next(iter(q['otherPages']))
        out.append(f"回到 {brief(q['otherPages'][n],3)} 查同名 {md(n)} 的实际作用域。")
    return ''.join(out)

def section(p,q):
    refs=refmap(p);cnt=q['lines']['counts'];get=lambda k:cnt.get(k,0)
    ts={t['line']:t for t in p['text']}
    ids=lambda a,n=6:brief((refs[x] for x in a),n)
    c=q['code'];h=[f"## {c}　{md(q['title'])}　{q['form']}",
        f"文档 `{p['uuid']}`，原行 {p['first']}～{p['last']}。板组 {md(p['boardTitle'])} `{md(p['board']) or 'UNKNOWN'}`。共 {q['count']} 个实例。",
        teach(p,q),
        f"内框 {coord(q['inner'])}（{q['mode']}），图签 {coord(q['titleBlock'])}。器件含脚范围 {coord(q['extent'])}。左上右下余量 {coord(q['margins'])}，不含字和线。",
        f"框外矩形 {len(q['offBoxes'])}，框外文字 {len(q['offText'])}。未归框 {len(q['ungrouped'])}。"+('跨内框候选 '+ids(q['outside'])+'。' if q['inner'] else '')+('触及图签内部候选 '+ids(q['titleHits'])+'。' if q['titleBlock'] else '')]
    if q['boxes']:
        rows=['|原行|形态|左上右下|归属实例举例|本体含脚留边|图中文字举例|','|---|---|---|---|---|---|']
        for b in sorted(q['boxes'],key=lambda b:((b['box'] or [0,0])[1],(b['box'] or [0])[0])):
            notes=brief((str(i)+' '+md(proj(ts[i]['text'])) for i in b['notes']),2)
            rows.append(f"|{b['line']}|{b['kind']}|{coord(b['box'])}|{ids(b['ids'],5)}|{coord(b['inset'])}|{notes}|")
        h.append('\n'.join(rows))
    if q['lanes']:h.append('相向框缝按原行号查。'+brief((f'{a} ↔ {b} 沿 {ax} 相距 {f(g)}' for a,b,ax,g in q['lanes']),10)+'。')
    if q['rowAxes']:
        h.append('**对齐与节距**\n\n'+'\n'.join(f"- {flip(a['axis'])}={f(a['fixed'])}，{ids(a['ids'])}。相邻锚点差 {coord(a['steps'][:8])}"+(' …' if len(a['steps'])>8 else '') for a in q['rowAxes'][:6]))
    if q['runs']:
        def run(r):
            b=r['bus'] or {};side=brief((f"脚 {md(x['pin'])} "+brief(map(md,x['names']),4) for x in b.get('sides',[])))
            return f"- {ids(r['ids'])} 沿 {r['axis']}，从 {f(r['start'])} 起，步长 {f(r['pitch'])}。{b.get('state','仅几何')}。{side}"
        h.append(f"共 {len(q['runs'])} 段等距序列，含交叠序列。明细见 runs。\n\n"+'\n'.join(run(r) for r in q['runs'][:8]))
    h.append(f"水平 {get('H')}、垂直 {get('V')}、斜段 {get('D')}、零长 {get('point')}。同组横竖端点 {len(q['lines']['bends'])}，异组内部正交交点 {len(q['lines']['crosses'])}。不据交点判断导通。")
    nets=sorted(q['nets'].items(),key=lambda a:(-bool(a[1]['stubs']),-len(a[1]['zones']),-bool(a[0] in q['otherPages']),-len(a[1]['labels'])))
    if nets:
        rows=[]
        for n,v in nets[:4]:
            points=brief((refs[i]+'.'+md(pin) for i,pin,x,y in v['pins']),4)
            tails=brief((str(k)+' '+a+f(t) for g,k,a,t in v['stubs']),3)
            rows.append(f"- {md(n)}　脚 {points}。标签 {len(v['labels'])}。单段带标签线（行、轴、长度）{tails}。他页同名候选 {brief(q['otherPages'].get(n,[]),4)}。")
        h.append('**线组与标签取样**\n\n'+'\n'.join(rows))
    off=brief((f'{md(k)} ({f(x)}, {f(y)}) 旋转 {f(r)} × {a}' for k,x,y,r,a in q['offsets']),4)
    h.append(f"重复文字偏移 ΔX、ΔY 取样为 {off}。文本同高 "+brief((f"Y={f(y)} × {len(ls)}" for y,ls in q['textRows']),4)+'。参考地候选 '+str(q['groundCount'])+' 个，共底 '+brief((f"Y={f(y)} × {len(ls)}" for y,ls in q['groundBottom']),3)+'。')
    return '\n\n'.join(h)
def atlas(p,q):
    vs=[]
    for c in p['components']:
        vs.append([c['ref'],c['id'],c['x'],c['y'],c['body'],c['line'],c['part'],
            [[a['key'],a['x'],a['y']] for a in c['attrs'] if positioned(a) and a['showValue'] and a['key'] in ('Designator','Value','Name')],
            [[a[0],a[3],a[4]] for a in c['pins']]])
    return dict(code=q['code'],title=q['title'],form=q['form'],board=q['boardTitle'],paper=q['inner'],stamp=q['titleBlock'],
        area=merge([q['inner'],q['extent'],q['lines']['extent']]+[r['box'] for r in q['boxes']]+[extent((v['x'],v['y']) for v in p['text'])]),
        zones=[[z['line'],z['box'],z['kind'],len(z['ids'])] for z in q['boxes'] if z['box']],
        notes=[[t['line'],t['text'],t['x'],t['y'],t.get('fontSize')] for t in p['text'] if positioned(t)],
        lines=p['segments'],parts=vs,
        labels=[[n,*s]for n,v in q['nets'].items() for s in v['labels']],
        flags=[[t['net'],t['x'],t['y'],t['line']] for t in p['flags'] if positioned(t) and t['net']],
        tip=teach(p,q).replace('\\',''))
PRACTICE={
1:'对照 U5、C11、U11 的锚点和真实脚。先连通级间路径，再把 C10 和 R4 放到上方，不将上半区切成孤立方块。',
3:'取 R9 到 R12 作左列，逐一找右侧实际比较单元。试把第二到第三行压到首行高度，指出会失去多少留白。',
6:'切换内框与全图。数八个图外注释框，再找 C27 所在排。先证明两条母线，最后检查整排右缘能否避开图签。',
14:'把本页和 S42 并排读。为两个出线方向各定一条标签基线。确认页间层次后才保留同名。',
17:'在 S06 给串联元件留出独立线段，转去 S09 核对端点。把沿途的支路与真正跨页的端头分开标注。',
20:'先圈转换器两侧的脚，再圈外接保护件。接口侧保留一条顺着支路阅读的通道，不把保护件误画成必经级。',
25:'在控制端、连接器和选配端各列一个端头。上拉留在对应域，分页后也要能找回哪一侧带选配。',
35:'先看纸张坐标正负和符号朝向。按收发双方角色排两列，避免为了统一朝向而交换 TX、RX。',
36:'把本页的端口追到 S03。以 R36 和 R37 的同侧脚对齐两行，预留分支值与选装说明位置。',
41:'按插座真实触点画局部分叉，再按功能把成对信号并排引出。检查标签能否区分重复触点和另一极性。',
60:'比较同高的两个器件端点和各自横向空间。调试端独立留字，不把另页相似名字当本页延长。',
72:'主控与排针分处不同区域。先在两端画同名短线试读，再比较跨区长线会穿过几个功能块。',
106:'先写实际脚名和网名。遇到极性或命名不一致，把待核说明放到对应端旁，不能按成对外观改名。',
121:'对照相距很远的两个端点。若无可见 NET 标签，继续查线组或端口符号，不能编出一对短线长度。',
139:'按连接器引脚实际方向排分支，把上拉和端口分出两条文字通道。遇到多页重复 J1 需先核页和单元。',
159:'将控制端和接口端分别设为两个局部主角。并列显示每条接收信号的真实序号，跨页核对顺序。',
164:'分别给控制脚和测量脚留一个可辨识出口。标签缺证时先查隐藏属性和真实端头，避免凭邻近文字连线。',
170:'把控制条件写在受控脚同侧。拉偏和选装条件各留一行，不让长使能线横穿两组器件。',
174:'将选择线和成组数据线分开读。为选择端点留端口名，避免因同列引脚连续就将它们画成总线。',
190:'先追同名线组到两个本地端头。再看 S03 重复灯列，逐路核实通道顺序后才复制相对坐标。',
10003:'先核驱动端口，转 S02 查 C5 开始的等距排。分别写脚 1 与脚 2 的网名，指出哪一侧需要分域。',
20022:'在缓冲器前后保留不同标签。再转 S02 取 R83 开始的一列，对比并列灯列，明确哪些只借节距。'}
def exercise(a,d,r):
    n=a['no'];found=[]
    for p,q in zip(d['pages'],r['pages']):
        names=[k for k in a['nets'] if k in q['nets']]
        if names:found.append((p,q,names[0]))
    p,q,key=found[0] if found else (d['pages'][0],r['pages'][0],None)
    card=quote(cardfile(n,d['group']).as_posix(),safe='/')
    t=[f"## {md(d['group'])} · [{n:03} {q['code']}]({card})　{md(a['topic'])}",PRACTICE[n]]
    for pg,v,k in found[:3]:
        names=refmap(pg);a1=v['nets'][k]
        pts=brief((f'{names[i]}.{md(pin)} ({f(x)},{f(y)})' for i,pin,x,y in a1['pins']),4)
        lab=brief((f'{ln} ({f(x)},{f(y)})' for _,ln,x,y,_ in a1['labels']),3)
        t.append(f"{v['code']}　{md(k)}。端点 {pts}。可见标签行与锚点 {lab}。")
    if not key:
        for target in (['U5','C11','U11'] if n==1 else ['C27','C35']):
            c=byref(p,target)[0]
            t.append(f"{target} 行 {c['line']}，锚点 ({f(c['x'])},{f(c['y'])})。")
    t.append(teach(p,q))
    t.append('第一层复核提醒　'+md(a['stop']))
    return '\n\n'.join(t)
def build():
    cat=read(OUT/'目录.json');bank={v['no']:v for v in read(REF/'第一层案例.json')}
    idx=['# 第二层　原理图构图目录','[离线图册](构图对照.html) · [操作手册](../../../08_Skills/jlc-drawing-replay/references/第二层原理图构图.md) · [分类练习](22类构图练习.md) · [核验与边界](核验与边界.md)',
         '先看[22 类构图比较](分类比较.md)。卡片按原分类存放。表中区数是有归属的矩形候选。量测不替代网络核对。卡片摘取代表对象，底稿与量测 JSON 覆盖全部页。']
    ex=['# 22 类构图练习','每类接续第一层的一例。先遮住证据，按题目从[图册](构图对照.html)找位置，再从卡片和 compose.py 逐脚回查。图上未见可显示的网名时，按引脚和对象回找。']
    stats=Counter();sg=Counter();bygroup=defaultdict(Counter);modes=Counter();src=[];menu=[];items=defaultdict(list);exset=set()
    for ent in cat:
        n=ent['no'];gp=ent['group'];missing=ent['state']=='MISSING'
        if missing:
            items[gp].append(f"|{n:03}|UNKNOWN 缺包|—|—|—|—|—|")
            continue
        d,r=project(n);src.append([n,d['sourceSHA']]);st=r['stats']
        stats.update(st);sg.update(d['stats']);bygroup[gp].update(st);bygroup[gp]['projects']+=1
        modes.update(v['mode'] for v in r['pages'])
        filepath=cardfile(n,gp)
        items[gp].append(f"|[{n:03}]({quote(filepath.as_posix(),safe='/')})|{md(d['name'])}|{len(r['pages'])}|{st.get('components',0)}|{st.get('zones',0)}|{st.get('runs',0)}|{st.get('PAIRED',0)}|")
        title=f"{n:03}　{md(d['name'])}"
        card=[f"# {title}",f"工程 `{d['uid']}`　摘要 `{d['sourceSHA']}`",
          f"[目录](../../第二层目录.md) · [构图对照](../../构图对照.html#{n}) · [底稿](../../图面底稿/{n:03}.json) · [量测](../../构图量测/{n:03}.json) · [字段与边界](../../核验与边界.md)",
          f"用 `python -X utf8 08_Skills/jlc-drawing-replay/scripts/compose.py show {n}` 锁定页。以下数值为图纸原生单位，按当前版本原行查。"]
        aa=[]
        for p,q in zip(d['pages'],r['pages']):
            card.append(section(p,q));aa.append(atlas(p,q))
        if not aa:card.append('无原理图页，构图 UNKNOWN。')
        save(L2/filepath,'\n\n'.join(card)+'\n')
        if n in bank:ex.append(exercise(bank[n],d,r));exset.add(gp)
        menu.append([n,gp,d['name'],len(aa),filepath.as_posix()])
        save(L2/'图册数据'/f'{n:03}.js','window.setProject('+js([n,aa])+');\n')
    require(len(exset)==len(bank)==len(items),'分类案例缺失')
    for g,rows in items.items():
        idx.append('## '+md(g));idx.append('\n'.join(['|编号|工程|页|实例|区|等距段|双侧支持段|','|---|---|---|---|---|---|---|']+rows))
    save(L2/'第二层目录.md','\n\n'.join(idx)+'\n')
    save(L2/'22类构图练习.md','\n\n'.join(ex)+'\n')
    write(L2/'汇总.json',dict(raw=sg,stats=stats,modes=modes,groups=bygroup,sources=src))
    write(L2/'图册索引.json',menu)
    print(len(menu),len(items),modes,stats)
def render():
    save(L2/'构图对照.html',(HERE/'compose_atlas.html').read_text('utf-8-sig').replace('/*MENU*/[]',js(read(L2/'图册索引.json'))))
if __name__=='__main__':
    if '--html' not in sys.argv:build()
    if (HERE/'compose_atlas.html').exists():render()
