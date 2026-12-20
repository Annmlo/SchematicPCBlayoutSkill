"""第一层电路理解。只读图板证据，独立于编辑器、无需网络。"""
import argparse
from circuit_scan import *
OK={'BOTH','GROUP'}
def card(d):return L1/'逐工程'/d['group']/f"{d['no']:03}.md"
def item(n):
    rec=next((x for x in read(OUT/'目录.json') if x['no']==n),None)
    if not rec:raise ValueError('工程编号不存在')
    if rec['state']=='MISSING':raise ValueError('MISSING，无原包，不能代入同名工程')
    d=read(graph(n))
    if d['uid']!=rec['uid'] or d['sourceSHA']!=rec['sourceSHA'] or d['no']!=n:raise ValueError('档案不同版，停止')
    return d
def get(d,code):
    sel=[q for q in d['pages']+d['boards'] if q['code']==code.upper() or code==q['uuid']]
    if len(sel)!=1:raise ValueError('页板不存在或不唯一，先用 show 编号')
    return sel[0]
def fmt(p):
    return (p['ref'] or '@'+p['id'])+'.'+p['pad']
def anchored(b,j):
    p=b['pins'][j]
    return fmt(p)+(f"({p['name']})" if p['name'] else '')+'='+str(p['net'] or '∅')
def display(b,j):
    p=b['pins'][j];note=''
    if 'page' in p:
        note=f" {p['page']} {p['obj']} 库行{p['lib']} 线组{p['wires']} 标签{p['labels']}"
    return f"{anchored(b,j)}  {p['state']}  板行{p['line']}"+note
def findref(b,ref):
    hits=[i for i,c in b['devices'].items() if (ref=='@'+i if ref.startswith('@') else c['ref']==ref)]
    if len(hits)!=1:raise ValueError(f'{ref} 缺失或不唯一，查 show 或用 @对象ID')
    return hits[0]
def pad(b,s):
    ref,dot,no=s.rpartition('.')
    if not dot or not no:raise ValueError('请输入 位号.焊盘号，保留字母和前导零')
    i=findref(b,ref)
    hit=[j for j in b['devices'][i]['pads'] if b['pins'][j]['pad']==no]
    if len(hit)!=1:raise ValueError(s+' 没有唯一焊盘')
    return hit[0]
def nearby(doc,gid):
    """Return clues at a line endpoint and at symmetric short-symbol gaps. Never union nets."""
    def ends(w):
        for k,x,y,u,v in w['segments']:
            yield (x,y),k
            yield (u,v),k
    here=dict(ends(doc['wires'][gid]))
    bypoint=defaultdict(list)
    for i,w in doc['wires'].items():
        if i!=gid:
            for pt,k in ends(w):bypoint[pt].append((i,k))
    for k,x,y,model,flag,title in doc['nonRef']:
        if (x,y) in here:yield ('同点标记',k,model,flag or title,(x,y))
        if 'SHORT' not in str(model).upper():continue
        for (u,v),line in here.items():
            if (x==u)==(y==v):continue
            far=xy(2*x-u,2*y-v)
            for other,otherline in bypoint.get(far,[]):
                yield ('间隙中点线索',k,model,(u,v),line,(x,y),far,otherline,other)
def trace(b,points):
    """Check ordered same-net pairs with an explicit change of terminal on each shared component."""
    if not points or len(points)%2:raise ValueError('每两项为同网端点，必须输入偶数项')
    pairs=[];last=None
    for a,z in zip(points[0::2],points[1::2]):
        x,y=pad(b,a),pad(b,z);p,r=b['pins'][x],b['pins'][y]
        if p['net']!=r['net'] or not p['net'] or x==y:
            raise ValueError('不构成同网的两个不同端点。'+display(b,x)+' | '+display(b,y))
        if any(t['state'] not in OK for t in (p,r)):
            raise ValueError('图板证据不足，查 net / part。'+display(b,x)+' | '+display(b,y))
        if last is not None and b['pins'][last]['id']!=p['id']:
            raise ValueError('相邻两段没有共用器件，暂不能组成一条链')
        if last is not None and b['pins'][last].get('obj')!=p.get('obj'):
            raise ValueError('经过不同原理图单元，按单元拆段，再确认内部功能关系')
        if last is not None and b['pins'][last].get('page')!=p.get('page'):
            raise ValueError('跨页单元，分段核对内部关系')
        pairs.append((x,y));last=y
    return pairs
def pathline(b,x):
    leg=lambda js:'、'.join(anchored(b,j) for j in js)
    return '输入 '+leg(x['input'])+'  |  输出支路 '+leg(x['output'])+'  |  用电端 '+leg(x['load'])+'  |  参考端 '+leg(x['back'])
def relation(b,x):
    return x['rule']+' ['+x['grade']+'] '+'，'.join(anchored(b,j) for j in x['pads'])
def source(d,code):
    data=read(base(d['no']))
    if data['sourceSHA']!=d['sourceSHA']:raise ValueError('底稿不同版')
    return next(x for x in data['docs'] if x['code']==code)
def run(a):
    if a.action=='list':
        found=0
        for x in read(OUT/'目录.json'):
            line=f"{x['no']:03} {x['group']} {x['name'] or '名称未知'} {x['state']}"
            if a.text.casefold() in line.casefold():print(line);found+=1
        if not found:raise ValueError('未找到工程')
        return
    d=item(a.no)
    print(f"{a.no:03} {d['name']}  工程 {d['uid']}  |  {card(d)}")
    if a.action=='show':
        if not d['pages'] and not d['boards']:print('NO-DOC 无原理图页及 PCB');return
        for q in d['pages']:
            print(q['code'],q['title'],'板组',q['board'] or 'UNKNOWN',len(q['members']),'实例',len(q['zones']),'框内分组')
        for b in d['boards']:
            print(b['code'],b['title'],b.get('boardTitle') or '-',b['board'] or 'UNKNOWN',b['pages'],'网数',len(b['nets']),'电源链',len(b['paths']),b['states'])
        return
    q=get(d,a.code);print(q['code'],q['uuid'],'板组',q['board'] or 'UNKNOWN')
    if a.action in ('page','wire','symbol'):
        if 'members' not in q:raise ValueError('需要 S 页')
        if a.action=='page':
            print('类别候选',q['counts'])
            r={v[1]:v[0] for v in q['members']}
            for z in q['zones']:print('框行',z['frame'],z['captions'],[r[i] for i in z['members']])
            for v in q['members']:print(v)
        elif a.action=='symbol':
            doc=source(d,q['code']);parts=[c for c in doc['parts'] if c['ref']==a.ref]
            if not parts:raise ValueError('此页无该位号')
            from circuit_graph import endpoint
            for c in parts:
                print(c['id'],c['part'],c['model'],c['value'],'实例行',c['line'],'单元',c['unit'])
                for p in c['pins']:
                    groups,names,flags=endpoint(p,c)
                    print(p[0],p[1],'库行',p[3],'线组',groups,'标签',names,'同点符号',flags)
        else:
            doc=source(d,q['code']);hit=False
            for i,w in doc['wires'].items():
                if i==a.wire or a.wire in w['names']:
                    hit=True;print(i,'原行',w['line'],'标签',w['names'],'脚端',q['groups'].get(i,[]),'直段原行',[r[0] for r in w['segments']])
                    for clue in nearby(doc,i):print(*clue,'。仅几何线索，电气语义待核。')
            if not hit:raise ValueError('无线组或显式同名网，改查 symbol')
        return
    if 'nets' not in q:raise ValueError('需要 B 板')
    b=q
    if a.action=='net':
        if a.net not in b['nets']:raise ValueError('无同名焊盘网，核大小写及 PowerShell 单引号')
        js=b['nets'][a.net];print(b['kinds'][a.net],len(js),'条 PAD_NET。以下按源文件出现顺序。')
        for j in js:print(display(b,j))
        print('同名图元计数',source(d,q['code'])['netObjects'].get(a.net,{}),'。不能据此确认实际铜连通。')
    elif a.action=='part':
        i=findref(b,a.ref);c=b['devices'][i]
        print(c['model'],c['value'],c['kind'],c['basis'],c['state'],'实例行',c['line'],'原图单元',c['sources'])
        for j in c['pads']:print(display(b,j))
        for r in b['links']:
            if any(b['pins'][j]['id']==i for j in r['pads']):print(relation(b,r))
        if not c['pads']:print('没有 PAD_NET 记录，不能推断无电气功能')
    elif a.action=='power':
        print('拓扑候选，需核使能、工作状态、实际回流和负载。')
        for p in b['paths']:print(pathline(b,p))
        for r in b['links']:
            if r['rule'] in ('开关脚与电感','电源器件输入输出候选','使能依赖','反馈脚与双电阻','同器件供电与地脚'):print(relation(b,r))
        if not b['paths']:print('UNKNOWN 未识别有双侧端点依据的源、负载与共同参考端组合。')
    elif a.action=='signals':
        for r in b['links']:
            if r['rule'] in ('输出到输入候选','多个输出标记','输出与其他端点','接口同网端点','输出到输入的无源支路','复位依赖','RC支路','控制或输入偏置','启动选择依赖'):
                print(relation(b,r))
        print('方向需核功能复用、控制状态和工作模式。')
    elif a.action=='trace':
        pairs=trace(b,a.points)
        for i,(x,y) in enumerate(pairs):
            if i:print('同一器件上继续检查，内部行为和导通条件待核。')
            print(display(b,x));print(display(b,y))
        print('同网端点及器件衔接有据。此检查不判断导通、极性、真实流向或回流铜路径。')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    sub.add_parser('list',help='搜索工程或类别').add_argument('text',nargs='?',default='')
    for key,detail,extra in [('show','板组和页面',None),('page','原理图分组与位号',None),('symbol','原理图器件的逐脚接点','ref'),('wire','按 WIRE ID 或原图网名查接点','wire'),('part','查板端器件及其依赖','ref'),('net','查板端网名','net'),('trace','检查指定的同网端点对','points'),('power','电源与参考端候选',None),('signals','信号及控制候选',None)]:
        a=sub.add_parser(key,help=detail);a.add_argument('no',type=int)
        if key!='show':a.add_argument('code')
        if extra:a.add_argument(extra,nargs='+' if extra=='points' else None)
    try:run(p.parse_args())
    except (ValueError,KeyError,OSError,StopIteration) as e:
        print('停止。',e,file=sys.stderr);sys.exit(2)
if __name__=='__main__':main()
