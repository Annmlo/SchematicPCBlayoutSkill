"""Build human-readable learning cards and corpus coverage from the measured graphs."""
from circuit import *
from urllib.parse import quote
GUIDE=ROOT/'08_Skills/jlc-drawing-replay/references'
def safe(s):
    return re.sub(r'[\r\n\t ]+',' ',str(s)).replace('|','／').replace('`','′').replace('<','〈').replace('>','〉').replace('[','【').replace(']','】').replace('!','！').strip()
def head(a,k=7):
    a=list(a)
    return '、'.join(safe(x) for x in a[:k])+(f' 等 {len(a)} 项' if len(a)>k else '')
def ins(s):return '`'+safe(s)+'`'
def count(c):return head((f'{k} {n}' for k,n in Counter(c).most_common()),12)
def page(q):
    out=[f"### {q['code']}　{safe(q['title'])}　板组 {q['board'] or '未知'}",'',f"有位号实例 {len(q['members'])}。{count(q['counts']) or '没有可追的位号'}。",'']
    members={v[1]:v[0] for v in q['members']}
    for z in q['zones']:
        hint=head((t[1] for t in z['captions']),2)
        out.append(f"- 框行 {z['frame']}　{ins(hint) if hint else '无标题线索'}　{head((members[i] for i in z['members']),14)}")
    groups=q['groups']
    if groups:
        gs=sorted(groups,key=lambda w:(w in q['named'] and q['named'][w][0] in ('GND','VCC','3V3'),len(groups[w])<2,-len(groups[w])))
        for i in gs[:3]:
            out.append(f"- 线组 {ins(i)}　{ins(head(q['named'].get(i,[])) or '无显式网名')}　"+head((r+'.'+p for r,p,*_ in groups[i]),8))
    if not q['zones'] and q['members']:out.append('- 没有可靠矩形分组。从已知芯片或接口开始追。首批位号 '+head(members.values(),12))
    return out+['']
def board(b,no):
    c=b['code'];dev=b['devices'];pos=b['pins']
    out=[f"### {c}　{safe(b['boardTitle'] or '板组未知')} / {safe(b['title'])}",'',
        f"文档 {ins(b['uuid'])}。同组页面 {head(b['pages'],30) or 'UNKNOWN'}。{len(b['nets'])} 条非空焊盘网，{len(pos)} 条焊盘网络记录。",
        count(b['states']) or '无 PAD_NET 数据。不能推断为无电气功能。','']
    if not b['pages']:out.extend(['**板组不足以对应原图，以下只作板侧线索。**',''])
    if not pos:return out
    out.append('**先认器件与端口**\n')
    mods=sorted(b['modules'],key=lambda v:(v['kind']=='未定',-len(v['signal'])))
    for m in mods[:7]:
        a=dev[m['id']];ids=m['feeds']+m['returns']+m['controls']
        core=head((anchored(b,j) for j in ids),6)
        out.append(f"- {ins(a['ref'] or '@'+m['id'])}　{safe(a['model'] or '型号未定')}　{a['kind']}（{a['basis']}），{len(m['signal'])} 个非电源类端点候选。"+(f"抽查 {core}。" if core else '')+
                   ('同网邻件 '+head([dev[i]['ref'] or '@'+i for i in m['neighbors']],6) if m['neighbors'] else ''))
    if not mods:out.append('- 没有识别到可用的核心器件。查独立元件、接插件及未匹配的板端。')
    out.extend(['','**再追供电、参考端和工作条件**',''])
    for x in b['paths'][:4]:out.append('- '+safe(pathline(b,x)))
    if not b['paths']:out.append('- UNKNOWN。没有确认输入、输出或开关支路、负载供电脚、共同参考端全部可追的组合。查电源入口和每个独立域。')
    links=b['links'];priority={'图板有据':0,'板侧候选':1,'待消歧':2}
    for title,rules in [('',('电源器件输入输出候选','开关脚与电感','反馈脚与双电阻','使能依赖','复位依赖','RC支路','启动选择依赖','晶振并接电容')),
                        ('**再追信号与负载**',('输出到输入的无源支路','输出到输入候选','输出与其他端点','多个输出标记','接口同网端点','控制或输入偏置','指示支路','双电阻中点'))]:
        if title:out.extend(['',title,''])
        for rule in rules:
            a=[t for t in links if t['rule']==rule]
            if not a:continue
            x=min(a,key=lambda u:priority[u['grade']])
            out.append(f"- {rule}，共 {len(a)} 条，示例 {x['grade']}　"+head((anchored(b,j) for j in x['pads']),9))
    cross=[]
    for n,js in b['nets'].items():
        if b['kinds'][n] in ('电源候选','参考地候选'):continue
        labels={pos[j].get('page') for j in js if pos[j]['state'] in OK}
        if len(labels)>1:cross.append((n,labels))
    if cross:out.append('- 有端点支持的跨页网　'+head((n+' '+'/'.join(sorted(p)) for n,p in cross),5))
    choices=sorted((n for n,js in b['nets'].items() if len(js)>=2),key=lambda n:(b['kinds'][n] in ('电源候选','参考地候选','匿名','其他'),-sum(pos[j]['state'] in OK for j in b['nets'][n])))
    if choices:
        for n in choices[:2]:
            js=b['nets'][n];out.append('- '+ins(n)+'　'+head((fmt(pos[j])+' '+pos[j]['state'] for j in js),6))
    out.extend(['','**先解决这些不确定项**',''])
    diff=[p for p in pos if p['state'] in ('CONFLICT','AMBIGUOUS','BLANK_PAD','MULTI')]
    for p in diff[:3]:
        out.append(f"- {ins(fmt(p))} 板行 {p['line']}，板网 {ins(p['net'] or '空')}，原图标签 {ins(p.get('labels',[]))}。{p['state']}，核对同版网表或多单元。")
    if not diff:out.append('- 没有筛出上述歧义。继续核未匹配项、跳线/选配、供电顺序和模式。')
    out.append(f"- 运行 {ins(f'power {no} {c}')} 和 {ins(f'signals {no} {c}')} 展开候选。统计只代表接点和关系，未验证功能、铜回路和导通状态。")
    return out+['']
def render(d,case):
    n=d['no']
    lines=[f"# {n:03}　{safe(d['name'])}",'',f"工程 {ins(d['uid'])}，源包 {ins(d['sourceSHA'])}。",
          f"[端点底稿](../../端点底稿/{n:03}.json) · [完整关系](../../电路关系/{n:03}.json) · [读图步骤](../../../../../08_Skills/jlc-drawing-replay/references/第一层电路理解.md)",'',
          '命令片段前加 `python -X utf8 08_Skills/jlc-drawing-replay/scripts/circuit.py`。BOTH 表示原图显式标签和板端同名，GROUP 表示同页同线组多端与板端同网。其余状态保持待核。图内文字只作资料。','']
    if case:lines.extend(['## 本类练习　'+case['topic'],'',case['how'],case['stop'],''])
    if not d['pages'] and not d['boards']:lines.append('没有 SCH_PAGE 或 PCB。库件不构成整机电路。')
    else:
        lines.extend(['## 原理图分组和局部接点','','框内成员与标题均是按位置得到的线索，同网端点用于复核模块边界。多单元保留各自脚号。',''])
        for q in sorted(d['pages'],key=lambda x:x['code']):lines.extend(page(q))
        lines.extend(['## 按板组追电气关系','','每块板单独检查。两个端点同网不代表同时导通。下文只列代表支路，完整关系见页首数据文件。',''])
        for b in d['boards']:lines.extend(board(b,n))
    p=card(d)
    if not p.resolve().is_relative_to(L1):raise ValueError(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text('\n'.join(lines)+'\n','utf8')
def run():
    cases={x['no']:x for x in read(GUIDE/'第一层案例.json')}
    lessons=['# 22 类实图练习','','先用 `show` 确认版本。每题在 B01 各查两张网络表，再看观察与边界。匿名网名在 PowerShell 中用单引号。','','```powershell',"$c = '08_Skills/jlc-drawing-replay/scripts/circuit.py'","python -X utf8 $c net 1 B01 '$1N1218'","python -X utf8 $c net 1 B01 '$1N1221'",'```','']
    cover=Counter();rows=[];groups=defaultdict(list);states=Counter();rules=Counter();projects=Counter();tagged=set()
    for x in read(OUT/'目录.json'):
        n=x['no'];g=x['group']
        if x['state']=='MISSING':
            groups[g].append(f'|{n}|无原包，UNKNOWN|—|—|—|—|—|');continue
        d=item(n);case=cases.get(n);render(d,case)
        rel=quote(card(d).relative_to(L1).as_posix())
        if case:
            tagged.add(g);b=get(d,'B01')
            lessons.extend([f"## {g} · [{n:03}](../{rel}) {case['topic']}",''])
            for net in case['nets']:
                js=b['nets'][net]
                lessons.append('- '+ins(net)+'　'+head((fmt(p)+' '+p.get('page','板端')+' '+p['state'] for p in (b['pins'][j] for j in js)),10))
            lessons.extend(['',case['how'],'',case['stop'],''])
        stats=d['stats'];a=stats.get('BOTH',0);u=stats.get('GROUP',0)
        groups[g].append(f"|[{n:03}](%s)|{safe(d['name'])}|{len(d['pages'])}/{len(d['boards'])}|{a}/{u}|{stats.get('netCount',0)}|{stats.get('powerPaths',0)}|{stats.get('dependencies',0)}|"%rel)
        cover.update(stats)
        projects.update({'有图板端点支持':int(bool(a+u)),'有电源链':int(bool(stats.get('powerPaths'))),'有依赖候选':int(bool(stats.get('dependencies')))})
        for b in d['boards']:
            states.update(b['states']);rules.update(t['grade'] for t in b['links'])
            projects['有图板端点支持的板']+=int(any(p['state'] in OK for p in b['pins']))
            projects['有电源链的板']+=int(bool(b['paths']))
            projects['有焊盘网的板']+=int(bool(b['nets']))
            projects['局部焊盘签名匹配的器件']+=sum(c['state']=='LOCAL_PADS' for c in b['devices'].values())
    if len(tagged)!=len(cases):raise ValueError('练习分类冲突')
    exam=L1/'分类练习';exam.mkdir(exist_ok=True)
    (exam/'22类读图.md').write_text('\n'.join(lessons),'utf8')
    report=['# 第一层　电路理解','','[执行手册](../../../08_Skills/jlc-drawing-replay/references/第一层电路理解.md) · [22 类读图](分类练习/22类读图.md) · [原包核对](原包重读.json) · [逐工程计数](图板关联.json) · [证据说明](核验与边界.md)','',
            f"本表含 {sum(len(v) for v in groups.values())} 个工程 ID，{len(groups)} 类。{projects['有图板端点支持']} 个工程有同板组图板端点支持，{projects['有电源链']} 个有可双侧追查的电源链候选。图板数含空文档，网数以板为单位。端点列左为显式同名，右为同组多端。候选可重叠。",'']
    for g,lines in groups.items():report.extend(['## '+g,'','|编号|工程|页/板|端点|非空焊盘网|电源链候选|依赖候选|','|---|---|---:|---:|---:|---:|---:|',*lines,''])
    (L1/'第一层目录.md').write_text('\n'.join(report),'utf8')
    write(L1/'证据统计.json',dict(counts=cover,states=states,dependencies=rules,coverage=projects))
    print(states);print(rules);print(projects)
if __name__=='__main__':run()
