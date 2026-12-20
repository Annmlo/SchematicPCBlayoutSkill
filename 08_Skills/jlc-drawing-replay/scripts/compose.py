"""Read-only layout lessons and paper exercises. Never modifies CAD data."""
from compose_measure import *
import argparse,math
from pathlib import Path

def project(n):
    require(scene(n).exists() and report(n).exists(),f'{n} 缺包或未量测，UNKNOWN')
    d,q=read(scene(n)),read(report(n))
    r=load(n)
    require(d['sourceSHA']==q['sourceSHA']==r['sourceSHA'] and d['uid']==q['uid']==r['uid'],'工程版本不一致，重扫')
    require(len(d['pages'])==len(q['pages']) and all((a["code"],a['uuid'])==(b['code'],b['uuid']) for a,b in zip(d['pages'],q['pages'])),'页面不匹配')
    return d,q

def getpage(n,code):
    d,r=project(n)
    for p,q in zip(d['pages'],r['pages']):
        if p['code']==code.upper():return p,q
    raise ValueError('页号不存在，可用 show 查看')

def byref(p,key):
    values=[c for c in p['components'] if c['id']==key or c['ref'].casefold()==key.casefold()]
    require(values,'本页无该位号或对象 ID')
    return values

def partdata(c,q):
    attrs=[]
    for a in c['attrs']:
        if positioned(a):
            attrs.append([a['key'],a['line'],a['showValue'],delta(a['x'],c['x']),delta(a['y'],c['y']),a['rotation']])
    return dict(c,offsets=attrs,zoneRows=[z['line'] for z in q['boxes'] if c['id'] in z['ids']])

def lookup(p,q,name):
    require(name in q['nets'],'本页未命中唯一命名的线组，按原始引脚或 ID 查')
    v=q['nets'][name];cs={c['id']:c for c in p['components']}
    pads=[[code,*a] for code,rows in p['boardEvidence'].items() for a in rows if a[2]==name]
    supported={(i,pin) for code,i,pin,net,state,line in pads if state in ('BOTH','GROUP')}
    return dict(v,name=name,otherPages=q['otherPages'].get(name,[]),
        byRef=[[cs[i]['ref'],pin,i,x,y] for i,pin,x,y in v['pins']],boardRows=pads,
        noPairedEvidence=[[cs[i]['ref'],pin,i] for i,pin,x,y in v['pins'] if (i,pin) not in supported],
        segments=[s for s in p['segments'] if s[1] in set(v['groups'])],
        caution='同名只供回查。boardRows 可能不全，逐脚核对第一层板组与焊盘。')

def pick(p,q,key,axis=None):
    cs=byref(p,key)
    require(len(cs)==1,'多单元或重号，先 part 再用对象 ID')
    matches=[r for r in q['runs'] if cs[0]['id'] in r['ids'] and (not axis or r['axis']==axis)]
    require(len(matches)==1,'没有唯一等距段。用 page 查 runs 后指定 --axis X 或 Y，或改用段内唯一成员')
    return matches[0]

def gridok(x,g):return abs(x/g-round(x/g))<1e-7

def draft(p,q,run,origin,pitch=None,grid=5):
    require(run['bus'] and run['bus']['state']=='PAIRED','拒绝双母线试排，先 check 查证两侧')
    require(len(run['zones'])<=1,'跨框整排不可直接搬移')
    a='XY'.index(run['axis']);cs={c['id']:c for c in p['components']}
    pcs=[cs[i] for i in run['ids']]
    require(len(set((v['sym'],v['angle'],v['mirror']) for v in pcs))==1,'符号、角度或镜像不同，逐件重排')
    pitch=run['pitch'] if pitch is None else pitch
    require(grid>0 and math.isfinite(grid) and math.isfinite(pitch) and pitch>=run['pitch'] and gridok(pitch,grid),'节距必须在网格上且不压缩源节距')
    require(all(math.isfinite(x) and gridok(x,grid) for x in origin),'原点离格')
    placed=[];rails=defaultdict(list);boxes=[]
    for j,c in enumerate(pcs):
        u=list(origin);u[a]+=j*pitch
        dx,dy=u[0]-c['x'],u[1]-c['y']
        require(c['body'] and area(c['body'])>0,'无本体范围')
        box=[x+b for x,b in zip(c['geometry'],[dx,dy,dx,dy])]
        require(not any(overlap(box,v) for v in boxes),'本体或引脚区域互压')
        boxes.append(box)
        for no,_,_,x,y,_,_ in c['pins']:
            hit=[round(x+dx,5),round(y+dy,5)]
            require(all(gridok(x,grid) for x in hit),'脚端离格，重新核对符号')
            rails[no].append(hit)
        attrs=[[b['key'],b['x']+dx,b['y']+dy,b['rotation']] for b in c['attrs'] if positioned(b)]
        placed.append(dict(ref=c['ref'],id=c['id'],anchor=u,attrs=attrs))
    for pts in rails.values():
        require(len({x[1-a] for x in pts})==1 and all(x[a]<y[a] for x,y in zip(pts,pts[1:])),'无法保留直线次序')
    return dict(state='练习草案，需核目标网表、字宽、图框及其他占位',placed=placed,pinsByNumber=rails,
                extent=merge(boxes),grid=grid,pitch=pitch)

def arrange(data):
    """Rows are in reading order. Each slot includes space for labels and routing."""
    g=data['grid'];m=data['margin'];h=data['gap'];inner=data['inner'];reserved=data['reserve']
    def good(x):return type(x) in (float,int) and math.isfinite(x)
    def valid(b):return isinstance(b,list) and len(b)==4 and all(good(n) for n in b) and b[0]<b[2] and b[1]<b[3]
    require(valid(inner) and isinstance(reserved,list) and all(valid(b) for b in reserved),'无有效图框或禁区')
    require(all(good(x) for x in [g,m,h]) and g>0 and h>=g and m>=0 and gridok(h,g),'网格、边距或通道错误')
    def snap(x):return round(math.ceil(x/g-1e-9)*g,6)
    start=snap(inner[0]+m);y=snap(inner[1]+m)
    safe=[inner[0]+m,inner[1]+m,inner[2]-m,inner[3]-m]
    require(valid(safe) and data['rows'],'内框过小或缺行')
    out={}
    for row in data['rows']:
        require(isinstance(row,list) and row,'空行')
        end=y;x=start
        for block in row:
            name=block['name'];w,b=block['content'];left,top,right,bottom=block['padding']
            text=block['labelWidth']
            require(isinstance(name,str) and name.strip() and name not in out,'模块名称重复或空')
            require(all(good(v) and v>0 for v in [w,b,text,left,top,right,bottom]),'留边、最长文字宽、本体宽高须正数')
            width=snap(max(text,w)+left+right);height=snap(top+b+bottom)
            zone=[x,y,x+width,y+height]
            require(contains(safe,zone),name+' 超出内框或挤占边距，换行、换幅或分页')
            for r in reserved:
                require(not overlap(zone,[r[0]-h,r[1]-h,r[2]+h,r[3]+h]),name+' 侵入预留区或间隙不足，调换块或分页')
            out[name]=dict(box=zone,contentStart=[snap(x+left),snap(y+top)],widthBudget=max(w,text))
            require(out[name]['contentStart'][0]+max(w,text)<=zone[2]-right+1e-6 and out[name]['contentStart'][1]+b<=zone[3]-bottom+1e-6,'内边距离格导致不足，增大到整格')
            x=zone[2]+h;end=max(end,zone[3])
        y=end+h
    return dict(state='纸面试排，仅验证矩形占位',grid=g,gap=h,slots=out)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest='task',required=True)
    subs.add_parser('arrange').add_argument('file',type=Path)
    for task in ['show','page','part','net','check','draft']:
        a=subs.add_parser(task)
        a.add_argument('number',type=int)
        if task=='show':continue
        a.add_argument('page')
        if task=='page':continue
        a.add_argument('key')
        if task in ('check','draft'):a.add_argument('--axis',choices=['X','Y'])
        if task=='draft':
            a.add_argument('--origin',nargs=2,type=float,required=True)
            a.add_argument('--grid',type=float,default=5)
            a.add_argument('--pitch',type=float)
    arg=parser.parse_args();op=arg.task
    def emit(o):print(json.dumps(o,ensure_ascii=False,allow_nan=False,indent=1))
    if op=='arrange':
        require(arg.file.resolve().is_relative_to(ROOT),'练习输入限本工作区')
        emit(arrange(json.loads(arg.file.read_text('utf-8-sig'))));return
    if op=='show':
        d,r=project(arg.number);print(r['name'],r['uid'],r['sourceSHA'])
        for q in r['pages']:print(q['code'],q['title'],q['form'],q['count'],'框',q['zones'],'等距段',len(q['runs']),q['uuid'])
        if not r['pages']:print('无原理图页')
        return
    p,q=getpage(arg.number,arg.page)
    if op=='page':emit(q)
    elif op=='part':emit([partdata(c,q) for c in byref(p,arg.key)])
    elif op=='net':emit(lookup(p,q,arg.key))
    else:
        r=pick(p,q,arg.key,arg.axis)
        if op=='check':
            cs={c['id']:c for c in p['components']}
            ends=[[cs[i]['ref'],i,pin,x,y,names] for i in r['ids'] for pin,_,_,x,y,_,names in cs[i]['pins']]
            emit(dict(r,refs=[cs[i]['ref'] for i in r['ids']],byPin=ends,caution='仅描述源样板，目标须独立查证'))
            require(r['bus'] and r['bus']['state']=='PAIRED','不可迁移双母线，仅供观察间距')
        else:emit(draft(p,q,r,arg.origin,arg.pitch,arg.grid))
if __name__=='__main__':
    try:main()
    except (ValueError,TypeError,KeyError,OSError,OverflowError) as exc:
        print('STOP',exc,file=sys.stderr);raise SystemExit(2)
