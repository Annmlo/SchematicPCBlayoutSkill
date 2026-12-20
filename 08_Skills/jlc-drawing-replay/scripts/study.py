"""嘉立创图板研读。例：python study.py show 6 S01"""
import argparse,datetime,sys
from replay import load,reconstruct,verify
from model import *
BASE=OUT/'复现输出'
def target(n,tag):
    if not BASE.resolve().is_relative_to(ROOT):raise ValueError('输出越界')
    p=BASE/(f'{n:03}_'+tag+'_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    p.mkdir(exist_ok=False,parents=True)
    return p
def doc(d,code):
    matches=[v for v in d['docs'] if code.upper()==v['code'] or code==v['uuid']]
    if len(matches)!=1:raise ValueError('文档不存在或不唯一，先 show 编号 或 show 编号 --docs')
    return matches[0]
def label(v):
    return f"{v['code']} {v.get('boardTitle') or '未指定板组'} / {v.get('title') or '-'}  UUID={v['uuid']}  行{v['first']}..{v['last']}"
def show(d,a):
    print(d['no'],d['name'],d['uid'],d['counts'],d['records'],'条原始记录')
    for v in ([doc(d,a.code)] if a.code else d['docs']):
        m=v.get('measure')
        if not (m or a.docs or a.code):continue
        print(label(v))
        if m:
            print('  位号实例',len(m['parts']),'直线方向',m['directions'],'等距组',len(m['arrays']),'板组ID',v.get('board'))
        if not a.code:continue
        print('原始类型',v['counts'])
        if not m:continue
        print('源坐标，PCB 为 mil，原理图保留文件 Y。锚点范围',m['anchors'])
        for r in m['arrays'][:6]:print('等距候选',str(r)[:230])
        print('文字偏移 [字段,Δx,Δy,原角度,次数]',m['offsets'][:5])
        print('文字 [字段,层,字号,角度,原点,字体,次数]',m['styles'][:5])
        print('注释样本',str(m['notes'][:5])[:360])
        if v['type']=='PCB':
            print('铜直线 [层,宽,段数,长度 mil]',m['widths'][:6])
            print('过孔 [孔径,外径,类型,个数]',m['vias'][:5])
        print('网络样本',list(m['network'])[:18])
        print('全部测量',path(a.no))
def pair(d,a):
    s,b=doc(d,a.sch),doc(d,a.board)
    if s['type']!='SCH_PAGE' or b['type']!='PCB' or not s.get('board') or s.get('board')!=b.get('board'):
        raise ValueError('板组不同或未知，拒绝按序号/同名位号拼图')
    print(label(s));print(label(b))
    def matches(q):return [p for p in q['measure']['parts'] if p[0]==a.ref]
    ls,lb=matches(s),matches(b)
    for side,ps in [('原理图源坐标',ls),('PCB mil',lb)]:
        for p in ps:print(side,p[:8])
    if not ls or not lb:raise ValueError('该位号在一侧缺失，请查其他页面或未转板信息')
    if len(ls)!=1 or len(lb)!=1:raise ValueError('位号非一对一，逐单元确认 partId、Channel ID 和脚号')
    if not ls[0][7] or ls[0][7]!=lb[0][7]:raise ValueError('Unique ID 缺失或不同，只能作候选')
    if ls[0][9] and lb[0][9] and ls[0][9]!=lb[0][9]:raise ValueError('封装不一致，需核对版本')
    print('同板组、位号和 Unique ID 一致。仍需核引脚与网络。')
def group_records(rows,a):
    attrs,parts,pads=lookup(rows)
    owners=set()
    devices=[]
    if a.ref:
        for i,v in parts.items():
            props=values(v,attrs[i])
            if props.get('Designator')==a.ref:owners.add(i);devices.append((i,props))
        if not owners:raise ValueError('本页找不到位号，请核对页面、大小写和多单元')
    if a.id:owners.add(a.id)
    if a.net:
        for i,aa in attrs.items():
            if any(x.get('value')==a.net for k,x in aa.items() if k in ('NET','Global Net Name','Net Name')):
                owners.add(i)
        owners.discard(None);owners.discard('')
    result=[]
    for (t,i),(k,h,v) in rows.items():
        p=v if isinstance(v,dict) else {}
        ids=unpack(i)
        match=(i in owners or p.get('parentId') in owners or p.get('lineGroup') in owners or
               (t=='PAD_NET' and len(ids)>1 and ids[1] in owners))
        if a.net:
            match=match or a.net in (p.get('netName'),p.get('padNet')) or (t=='NET' and ids[1:2]==[a.net])
        if (a.ref or a.net or a.id) and not match:continue
        if a.kind and t!=a.kind.upper():continue
        if a.layer is not None and p.get('layerId')!=a.layer:continue
        result.append([k,h,v])
    result.sort(key=lambda row:row[0])
    return result,devices,pads
def detail(d,a):
    q=doc(d,a.code)
    with zipfile.ZipFile(rawpath(d)) as z:
        if a.history:
            if a.ref or a.net or a.id or a.kind or a.layer is not None:raise ValueError('history 是整份文档，不能附加筛选条件')
            rows=list(selected(z,q));devices=[];pads={}
        else:rows,devices,pads=group_records(active(selected(z,q)),a)
        if not rows:raise ValueError('筛选无结果，不能断言网络不存在。查整页和未命名线组。')
        lookupdoc={v['uuid']:v for v in d['docs'] if v['uuid']}
        libs={};instances=[]
        for i,props in devices:
            resolved={};inherited={}
            for keyname in ('Device','Symbol','Footprint'):
                uid=props.get(keyname) or inherited.get(keyname)
                if not uid:continue
                lib=lookupdoc.get(uid)
                if not lib:resolved[keyname]=[uid,'UNKNOWN'];continue
                if uid not in libs:
                    libs[uid]=dict(code=lib['code'],title=lib.get('title'),rows=list(selected(z,lib)))
                if keyname=='Device':
                    for k,h,v in libs[uid]['rows']:
                        if h['type']=='META' and v:inherited=v.get('attributes') or {}
                resolved[keyname]=[uid,lib.get('title'),'instance' if props.get(keyname) else 'default']
            default=inherited.get('Value') if props.get('Value') is None else props['Value']
            print('实例',i,'Value 候选',str(default)[:80],resolved,'焊盘数',len(pads.get(i,[])))
            instances.append(dict(id=i,attributes=props,deviceDefaults=inherited,libraryUse=resolved,padMap=pads.get(i,[])))
        out=target(a.no,q['code'])/'明细.json'
        write(out,dict(sourceSHA=d['sourceSHA'],no=a.no,document=q['uuid'],code=q['code'],board=q.get('board'),
            native=True,history=a.history,selection=vars(a),instances=instances,rows=rows,libraries=libs))
        print(label(q),len(rows),'条，库文档',len(libs))
        for k,h,v in rows[:a.preview]:
            print(k,h['type'],str(h.get('id'))[:55],json.dumps(v,ensure_ascii=False)[:225])
        print('完整文件',out)
def bank(d,a):
    """Read-only comparison of two-pad net maps, gated by schematic identity."""
    s,b=doc(d,a.sch),doc(d,a.board)
    if s['type']!='SCH_PAGE' or b['type']!='PCB' or not s.get('board') or s.get('board')!=b.get('board'):
        raise ValueError('需同板组原理图与 PCB')
    if len(a.refs)<2 or len(set(a.refs))!=len(a.refs):raise ValueError('至少两个不同的位号')
    with zipfile.ZipFile(rawpath(d)) as z:
        _,_,pads=lookup(active(selected(z,b)))
    comparison=defaultdict(list)
    for ref in a.refs:
        left=[x for x in s['measure']['parts'] if x[0]==ref]
        right=[x for x in b['measure']['parts'] if x[0]==ref]
        if len(left)!=1 or len(right)!=1:raise ValueError(f'{ref} 缺失或多单元')
        l,r=left[0],right[0]
        if not l[7] or l[7]!=r[7] or (l[9] and r[9] and l[9]!=r[9]):
            raise ValueError(f'{ref} 图板身份或封装未对上')
        pad=pads.get(r[1],[])
        if len(pad)!=2 or any(len(t)<3 or not t[0] or not t[-1] for t in pad):
            raise ValueError(f'{ref} 需两个有网焊盘，实际记录 {pad}')
        key=tuple(sorted((str(t[0]),str(t[-1])) for t in pad))
        if key[0][0]==key[1][0] or key[0][1]==key[1][1]:
            raise ValueError(f'{ref} 不是两个可区分的端点')
        comparison[key].append(ref)
    for m,refs in comparison.items():print('、'.join(refs),' '.join(f'{pin}={net}' for pin,net in m))
    if len(comparison)>1:raise ValueError('焊盘与网络映射不同，禁止直接复制共用双母线。分组后逐端查原理图。')
    print('两端焊盘网名逐脚一致。仍须核对目标网表、极性、实际符号脚位及是否允许共用母线。')
    return comparison
def shift(d,a):
    q=doc(d,a.code);m=q.get('measure')
    if not m or not a.refs or len(set(a.refs))!=len(a.refs):raise ValueError('需要图板文档与不重复的位号')
    if not all(math.isfinite(v) for v in (a.x,a.y)):raise ValueError('坐标无效')
    ids={}
    for r in a.refs:
        matches=[p for p in m['parts'] if p[0]==r]
        if len(matches)!=1:raise ValueError(f'{r} 非唯一，不能平移')
        ids[matches[0][1]]=matches[0]
    src=next(iter(ids.values()))
    dx,dy=a.x-src[2],a.y-src[3]
    with zipfile.ZipFile(rawpath(d)) as z:rows=active(selected(z,q))
    attrs,parts,pads=lookup(rows)
    steps=[]
    for i,p in ids.items():
        text=[]
        for k,v in attrs[i].items():
            if not (v.get('keyVisible') or v.get('valueVisible')):continue
            if num(v.get('x')) and num(v.get('y')):
                xy=[round(v['x']+dx,7),round(v['y']+dy,7)]
            else:xy='UNKNOWN'
            text.append(dict(key=k,source=v,target=xy))
        dst=[round(p[2]+dx,7),round(p[3]+dy,7)]
        steps.append(dict(ref=p[0],id=i,source=parts[i],target=dst,angle=p[4],layer=p[5],mirror=p[6],text=text))
        print(p[0],p[2:4],'→',dst,'角度',p[4],'层',p[5],'显示属性',len(text))
    edge=None
    if q['type']=='PCB':
        from edge import screen
        with zipfile.ZipFile(rawpath(d)) as z:edge=screen(z,d,q,rows,steps,ids)
        print('封装丝印初筛',edge['state'],edge['scope'])
        for r in edge['results']:
            if r['state']=='OUTSIDE':print(r['ref'],'丝印中心线越界',r['centerOverrun'],'mil，源行',r['record'])
    out=target(a.no,'位置草案')/'位置草案.json'
    write(out,dict(no=a.no,code=q['code'],uuid=q['uuid'],sourceSHA=d['sourceSHA'],delta=[dx,dy],steps=steps,
                  edge=edge,state='REJECT' if edge and edge['state']=='OUTSIDE' else 'DRAFT',check='重新量引脚、封装、文字包围盒、板边和网络。未写入 EDA。'))
    print(out)
    if edge and edge['state']=='OUTSIDE':raise ValueError('草案越出原板外界，禁止直接采用。调整后重新测量。')
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    def mode(key,help,fields=()):
        a=sub.add_parser(key,help=help)
        if key!='list':a.add_argument('no',type=int)
        for f in fields:a.add_argument(f)
        return a
    mode('list','按类别、标题、编号检索').add_argument('keyword',nargs='?',default='')
    s=mode('show','看板组、类型、坐标和统计');s.add_argument('code',nargs='?');s.add_argument('--docs',action='store_true')
    mode('pair','同板组图板配对',['sch','board','ref'])
    mode('bank','核对两脚器件能否按同一脚序共用网络',['sch','board']).add_argument('refs',nargs='+')
    a=mode('detail','导出原始记录和关联库',['code'])
    g=a.add_mutually_exclusive_group()
    for k in ('ref','net','id'):g.add_argument('--'+k)
    a.add_argument('--type',dest='kind');a.add_argument('--layer',type=int);a.add_argument('--history',action='store_true')
    a.add_argument('--preview',type=int,default=3)
    a=mode('shift','保持原朝向，第一件锚点移到源坐标系目标位置',['code'])
    a.add_argument('x',type=float);a.add_argument('y',type=float);a.add_argument('refs',nargs='+')
    mode('replay','重建独立 EPRO2 并回读').add_argument('--tape',action='store_true')
    mode('verify','对副本逐成员比较',['file'])
    mode('plan','生成逐页研读和复现步骤')
    a=p.parse_args()
    if a.action=='list':
        total=0
        for x in read(OUT/'目录.json'):
            msg=f"{x['no']:03} {x['group']} {x['name'] or '名称未知'}  S={x.get('sch','?')} B={x.get('pcb','?')} {x['state']}"
            if a.keyword.casefold() in msg.casefold():print(msg);total+=1
        if not total:raise ValueError('无匹配工程')
        return
    d=load(a.no)
    if a.action=='show':show(d,a)
    elif a.action=='pair':pair(d,a)
    elif a.action=='detail':detail(d,a)
    elif a.action=='bank':bank(d,a)
    elif a.action=='shift':shift(d,a)
    elif a.action=='plan':
        from cards import card
        print(card(d))
    elif a.action=='verify':print(verify(d,a.file))
    elif a.action=='replay':
        out=target(a.no,'原样复现');file=out/f'{a.no:03}.epro2'
        if a.tape:
            with (out/'原始记录.jsonl').open('x',encoding='utf8',newline='\n') as t:r=reconstruct(d,file,t)
        else:r=reconstruct(d,file)
        write(out/'核验.json',r);print(r);print(file)
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,zipfile.BadZipFile) as exc:
        print('停止：',exc,file=sys.stderr);sys.exit(2)
