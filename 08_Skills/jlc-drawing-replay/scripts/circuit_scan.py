"""Layer 1 read-only extraction. Source order, local symbols, schematic endpoints and PCB pads."""
import sys,io,traceback,concurrent.futures
from model import *
from replay import load
L1=OUT/'第一层_电路理解'
def base(n):return L1/'端点底稿'/f'{n:03}.json'
def graph(n):return L1/'电路关系'/f'{n:03}.json'
def val(v):return str(v) if v is not None else ''
def xy(x,y):return round(x,5),round(y,5)
def at(p,loc,mirror_axis=0):
    x,y=loc
    if p.get('isMirror'):
        if mirror_axis==0:x=-x
        else:y=-y
    r=math.radians(p.get('rotation') or 0)
    c,s=math.cos(r),math.sin(r)
    return xy(p['x']+x*c+y*s,p['y']+y*c-x*s)
def stream(d):
    """All bytes re-read. Keep only the active records of one useful document at a time."""
    with zipfile.ZipFile(rawpath(d)) as z:
        main=entry(z)
        for name,size,digest in d['members']:
            if name!=main and sha(z.read(name))!=digest:raise ValueError('附件不匹配')
        with z.open(main) as f:
            pos=0
            for doc in d['docs']:
                buf=f.read(doc['size'])
                if sha(buf)!=doc['sha256'] or doc['first']!=pos+1:raise ValueError('文档边界或内容不符')
                keep=doc['type'] in ('DEVICE','SYMBOL','PCB','SCH_PAGE')
                rows={}
                for line in io.BytesIO(buf):
                    pos+=1
                    if not keep:continue
                    h,b=split(line)
                    if doc['type']=='DEVICE' and h['type']!='META':continue
                    if doc['type']=='SYMBOL' and h['type'] not in ('PIN','ATTR','PART'):continue
                    item=key(h,pos)
                    if b:rows[item]=(pos,h,json.loads(b))
                    else:rows.pop(item,None)
                if pos!=doc['last']:raise ValueError('行号不一致')
                if keep:yield doc,rows
            if f.read(1) or pos!=d['records']:raise ValueError('原始流未读完')
def library(q,rr):
    attrs,_,_=lookup(rr)
    groups=defaultdict(list)
    for (t,i),(k,h,v) in rr.items():
        if t!='PIN':continue
        a=attrs[i]
        def get(tag):return val(a.get(tag,{}).get('value'))
        groups[v.get('partId') or ''].append([get('Pin Number'),get('Pin Name'),get('Pin Type'),k,v.get('x'),v.get('y')])
    return groups
def device(q,rr):
    for (t,i),(k,h,v) in rr.items():
        if t=='META':
            a=v.get('attributes') or {}
            return dict(title=v.get('title'),tags=v.get('tags') or [],line=k,
                        attrs={n:a.get(n) for n in ('Name','Value','Manufacturer Part','Symbol','Footprint','Global Net Name','Convert to PCB','Add into BOM','Supplier Part')})
    return {}
def component(i,v,attrs,devs,rr):
    a=values(v,attrs[i]);dev=devs.get(a.get('Device'),{})
    def get(k):
        r=a.get(k)
        return dev.get('attrs',{}).get(k) if r is None else r
    return dict(id=i,line=rr['COMPONENT',i][0],ref=val(a.get('Designator')),uid=val(a.get('Unique ID')),device=a.get('Device'),
                part=v.get('partId'),symbol=get('Symbol'),foot=get('Footprint'),model=get('Manufacturer Part') or dev.get('title'),
                value=get('Value'),name=get('Name'),tags=dev.get('tags',[]),libLine=dev.get('line'),flag=get('Global Net Name'),
                convert=get('Convert to PCB'),bom=get('Add into BOM'))
def extract_page(q,rr,libs,devs):
    attrs,parts,_=lookup(rr)
    points=defaultdict(set);wires={};flags=defaultdict(list);rects=[];notes=[];instances=[];free=[]
    for (t,i),(k,h,v) in rr.items():
        if t=='WIRE':
            a=attrs.get(i,{})
            names=[val(a[x].get('value')) for x in ('NET','Global Net Name') if x in a and a[x].get('value')]
            wires[i]=dict(line=k,names=sorted(set(names)),segments=[])
        if t=='RECT' and not v.get('rotation'):
            x1,y1,x2,y2=[v.get(x) for x in ('dotX1','dotY1','dotX2','dotY2')]
            if all(num(b) for b in (x1,x2,y1,y2)):rects.append([k,min(x1,x2),min(y1,y2),max(x1,x2),max(y1,y2)])
        if t=='TEXT':notes.append([k,v.get('x'),v.get('y'),val(v.get('value') or v.get('text'))])
    for (t,i),(k,h,v) in rr.items():
        if t!='LINE':continue
        gid=v.get('lineGroup')
        if not gid or gid not in wires:continue
        start=xy(v['startX'],v['startY']);end=xy(v['endX'],v['endY'])
        points[start].add(gid);points[end].add(gid)
        wires[gid]['segments'].append([k,*start,*end])
    for i,v in parts.items():
        c=component(i,v,attrs,devs,rr)
        if c['ref']:continue
        loc=xy(v['x'],v['y'])
        free.append([c['line'],*loc,c['model'],c['flag'],c['name']])
        if c['flag']:flags[loc].append([c['line'],val(c['flag'])])
    def touch(loc):
        gids=sorted(points.get(loc,()))
        names={name for gid in gids for name in wires[gid]['names']}
        localflags=flags.get(loc,[])
        # Never propagate a guessed net assignment through a plain crossing.
        return [*loc,gids,sorted(names),localflags]
    for i,v in parts.items():
        if not attrs[i].get('Designator',{}).get('value') and not (v.get('attrs') or {}).get('Designator'):continue
        c=component(i,v,attrs,devs,rr)
        g=libs.get(c['symbol'],{});p=c['part'] or ''
        state='EXACT' if p in g else 'ONE' if len(g)==1 else 'UNKNOWN'
        pins=g.get(p) if state=='EXACT' else next(iter(g.values())) if state=='ONE' else []
        c.update(x=v['x'],y=v['y'],rotation=v.get('rotation'),mirror=v.get('isMirror'),unit=state,pins=[])
        for number,name,direction,k,x,y in pins:
            ok=num(x) and num(y)
            hit=touch(at(v,(x,y))) if ok else None
            alt=touch(at(v,(x,y),1)) if ok and v.get('isMirror') else None
            c['pins'].append([number,name,direction,k,hit,alt])
        instances.append(c)
    return dict(parts=instances,notes=notes,rects=rects,wires=wires,nonRef=free)
def extract_board(q,rr,devs):
    attrs,parts,_=lookup(rr);placed={};pads=[];nets=defaultdict(Counter);unassigned=[]
    for i,v in parts.items():
        c=component(i,v,attrs,devs,rr);placed[i]=c
    for (t,i),(k,h,v) in rr.items():
        if not isinstance(v,dict):continue
        if t=='PAD_NET':
            key=unpack(i)
            if len(key)<3:unassigned.append([k,i,v.get('padNet')]);continue
            pads.append([key[1],val(key[2]),val(v.get('padNet')),k,key[3:]])
        elif t in ('VIA','LINE','ARC','POUR','POURED','FILL','PAD','TEARDROP') and v.get('netName'):
            if t in ('LINE','ARC') and not copper(v.get('layerId')):continue
            nets[val(v['netName'])][t]+=1
    return dict(placed=placed,pads=pads,netObjects=nets,unassigned=unassigned)
def scan(n):
    d=load(n);libs={};devs={};docs=[];waiting=[]
    for q,rr in stream(d):
        if q['type']=='DEVICE':devs[q['uuid']]=device(q,rr)
        elif q['type']=='SYMBOL':libs[q['uuid']]=library(q,rr)
        else:waiting.append((q,rr))
    stats=Counter()
    for q,rr in waiting:
        s=q['type']=='SCH_PAGE'
        v={x:q.get(x) for x in ('code','uuid','title','board','boardTitle','schematic','first','last')}
        v.update(extract_page(q,rr,libs,devs) if s else extract_board(q,rr,devs))
        if s:
            stats.update(pages=1,instances=len(v['parts']),wireGroups=len(v['wires']),pins=sum(len(c['pins']) for c in v['parts']),
                         noPins=sum(not c['pins'] for c in v['parts']),wireNames=sum(bool(g['names']) for g in v['wires'].values()))
            if len(v['parts'])!=len(q['measure']['parts']) or len(v['wires'])!=q['active'].get('WIRE',0):raise ValueError('图面计数不一致 '+q['code'])
        else:
            stats.update(boards=1,padRecords=len(v['pads']),padUnknown=len(v['unassigned']),pcbRefs=sum(bool(p['ref']) for p in v['placed'].values()))
            if len(v['pads'])+len(v['unassigned'])!=q['active'].get('PAD_NET',0):raise ValueError('焊盘计数不一致')
        docs.append(v)
    result={k:d[k] for k in ('no','name','uid','group','sourceSHA','records')}
    result.update(docs=docs,stats=stats)
    write(base(n),result)
    return dict(no=n,state='READ',sourceSHA=d['sourceSHA'],records=d['records'],stats=stats)
def attempt(n):
    try:return scan(n)
    except Exception:
        traceback.print_exc();return dict(no=n,state='ERROR')
def batch(fn,report):
    cat=read(OUT/'目录.json');only={int(i) for i in sys.argv[1:]}
    todo=[x['no'] for x in cat if x['state']!='MISSING' and (not only or x['no'] in only)]
    if only and not todo:raise ValueError('无可读工程')
    results=[]
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:
        for x in pool.map(fn,todo):
            results.append(x)
            if len(results)%20==0 or x['state']=='ERROR' or only:print(len(results),x['no'],x['state'],flush=True)
    if not only:
        results.extend(dict(no=x['no'],state='MISSING',uid=x['uid']) for x in cat if x['state']=='MISSING')
        write(L1/report,sorted(results,key=lambda x:x['no']))
    print(Counter(x['state'] for x in results))
    print(sum((Counter(x.get('stats')) for x in results),Counter()))
    if any(x['state']=='ERROR' for x in results):sys.exit(1)
if __name__=='__main__':batch(attempt,'原包重读.json')
