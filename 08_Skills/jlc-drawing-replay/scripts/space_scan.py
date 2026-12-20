"""Layer 3. Verify each archived member and retain PCB planning evidence, in native mil."""
from compose_measure import *
from pathlib import Path
L3=OUT/'第三层_PCB空间规划'
def raw(n):return L3/'板面底稿'/f'{n:03}.json'
def plan(n):return L3/'空间量测'/f'{n:03}.json'
def sub(v,keys):return {k:v[k] for k in keys.split() if k in v}
def docs(d):
    with zipfile.ZipFile(rawpath(d))as z:
        main=entry(z)
        for fn,size,digest in d['members']:
            if fn!=main:require(sha(z.read(fn))==digest,fn)
        with z.open(main) as f:
            pos=0
            for q in d['docs']:
                require(f.tell()==q['offset'] and q['first']==pos+1,q['uuid'])
                b=f.read(q['size']);require(sha(b)==q['sha256'],q['uuid'])
                if q['type'] in ('PCB','FOOTPRINT'):
                    r={}
                    for line in io.BytesIO(b):
                        pos+=1
                        if q['type']=='FOOTPRINT' and not any(t in line[:96] for t in (b'"PAD"',b'"POLY"',b'"REGION"',b'"FILL"')):continue
                        h,a=split(line);it=key(h,pos)
                        if not a:r.pop(it,None);continue
                        v=json.loads(a)
                        r[it]=(pos,h,v)
                    yield q,r
                else:pos+=b.count(b'\n')+int(bool(b) and not b.endswith(b'\n'))
                require(pos==q['last'],q['code'])
            require(pos==d['records'] and not f.read(1),'末行')
def pads(k,v):
    return [k,v.get('num'),v.get('layerId'),v.get('centerX'),v.get('centerY'),v.get('padAngle'),v.get('defaultPad'),v.get('hole'),v.get('plated'),v.get('padOffsetX'),v.get('padOffsetY'),v.get('relativeAngle'),bool(v.get('specialPad'))]
def shape3(k,t,i,v):
    return dict(line=k,id=i,type=t,**sub(v,'layerId path width prohibitType regionType polyType locked name startX startY endX endY angle netName'))
def fp(q,rr):
    part=dict(title=q.get('title'),first=q['first'],pads=[],geometry=[])
    for (t,i),(k,h,v) in rr.items():
        if not isinstance(v,dict):continue
        if t=='PAD':part['pads'].append(pads(k,v))
        if t=='REGION' or t in ('FILL','POLY')and v.get('layerId') in (48,11,12,47):part['geometry'].append(shape3(k,t,i,v))
    return part
def extract(q,rr,b,g,zone,libs):
    require(q['uuid']==b['uuid']==g['uuid'] and q['board']==b['board']==g['board'],q['code'])
    require(Counter(t for t,i in rr)==Counter(q['active']),q['code'])
    a=sub(q,'code uuid title board boardTitle first last sha256 active')
    a.update(objects=[],figures=[],pad=[],layers=[],mechanical=[],panel=[],canvas=[],stack=[])
    ends=set();score=defaultdict(Counter);evidence=defaultdict(list)
    for (t,i),(k,h,v) in rr.items():
        if not isinstance(v,dict):continue
        l=v.get('layerId')
        if t=='LAYER' and l is None:
            codes=unpack(i);l=codes[1] if len(codes)>1 else None
        if t=='LAYER':a['layers'].append([k,l,v.get('layerType'),v.get('use'),v.get('locked'),v.get('layerName')])
        if t=='LAYER_PHYS':a['stack'].append([k,i,sub(v,'zIndex material thickness')])
        if t=='PANELIZE':a['panel'].append([k,v])
        if t=='CANVAS':a['canvas'].append([k,sub(v,'unit originX originY gridSize snapSize')])
        if t in ('BOARD','BOSS','SHELL','SHELL_ENTITY','CREASE','DIMENSION','FPC_FILL','LAYER_FILL','OBJ'):
            a['mechanical'].append([k,t,i,l,sub(v,'x y width height rotation locked groupId type name')])
        if t=='REGION' or l in (11,12,47) and t in ('LINE','ARC','POLY','FILL'):a['figures'].append(shape3(k,t,i,v))
        if t=='PAD':a['pad'].append([i,v.get('netName'),pads(k,v)])
        if t in ('LINE','ARC') and copper(l) and v.get('netName'):
            for end in ('start','end'):
                x,y=v.get(end+'X'),v.get(end+'Y')
                if num(x) and num(y):ends.add((v['netName'],round(x,1),round(y,1)))
    for p in g['pins']:
        if p['net'] and p['state'] in ('BOTH','GROUP'):evidence[p['id']].append([p['pad'],p['net'],p['line'],p['state'],p.get('page'),p.get('obj')])
    nets=defaultdict(set)
    for id_,pad,net,k,*_ in b['pads']:
        if net:nets[id_,str(pad)].add(net)
    for i,c in b['placed'].items():
        k,_,v=rr['COMPONENT',i];require(k==c['line'],i)
        dev=g['devices'].get(i,{})
        row=dict(id=i,ref=c['ref'],uid=c['uid'],line=k,model=c['model'],foot=c['foot'],kind=dev.get('kind'),match=dev.get('state'),
                 **sub(v,'layerId x y angle locked groupId partitionId footprintPrimitives'))
        row['confirmed']=evidence[i]
        pairs={(p[4],p[5])for p in evidence[i]}
        row['sources']=[[s,j,zone.get((s,j)),(s,j) in pairs]for s,j,*_ in dev.get('sources',[])]
        a['objects'].append(row)
        lib=libs.get(c['foot'],{})
        # Compare eight affine conventions using co-located named copper endpoints, not screen orientation.
        angle=math.radians(v.get('angle') or 0);co=math.cos(angle);si=math.sin(angle);l=v.get('layerId')
        for pad in lib.get('pads',[]):
            _,pin,_,x,y=pad[:5];ns=nets.get((i,str(pin)))
            if not ns or not num(x) or not num(y):continue
            s=score[str(l)];s['samples']+=1
            for ax,ay,sign in itertools.product((1,-1),repeat=3):
                tx=round(v['x']+ax*x*co-ay*y*si*sign,1);ty=round(v['y']+ax*x*si*sign+ay*y*co,1)
                if any((u,tx,ty)in ends for u in ns):s[f'{ax},{ay},{sign}']+=1
    a['fit']=score
    require(len(a['objects'])==q['active'].get('COMPONENT',0),'器件覆盖')
    return a
def scan3(n):
    d=load(n);b=read(base(n));g=read(graph(n));r=read(report(n))
    require(all(x['sourceSHA']==d['sourceSHA'] and x['uid']==d['uid']for x in (b,g,r)),'前两层版本')
    zone={(p['code'],i):t['line']for p in r['pages']for t in p['boxes']for i in t['ids']}
    libs={};todo=[];stats=Counter();fsize=0
    for q,rr in docs(d):
        if q['type']=='FOOTPRINT':
            libs[q['uuid']]=fp(q,rr);fsize+=1
        else:todo.append((q,rr))
    boards=[]
    for q,rr in todo:
        c=q['code'];t=extract(q,rr,next(x for x in b['docs']if x['code']==c),next(x for x in g['boards']if x['code']==c),zone,libs)
        boards.append(t)
        stats.update(boards=1,pcbRows=q['last']-q['first']+1,objects=len(t['objects']),refs=sum(bool(o['ref'])for o in t['objects']),figures=len(t['figures']),pads=len(t['pad']),mechanical=len(t['mechanical']))
    stats.update(footprints=fsize,records=d['records'])
    use={o['foot'] for a in boards for o in a['objects']}
    write(raw(n),dict(**sub(d,'no name uid group sourceSHA'),boards=boards,libs={i:v for i,v in libs.items()if i in use},stats=stats))
    return dict(no=n,state='READ',sourceSHA=d['sourceSHA'],stats=stats)
def run3(fn,n):
    try:return fn(n)
    except Exception:
        traceback.print_exc();return dict(no=n,state='ERROR')
def batch3(fn,file):
    cat=read(OUT/'目录.json');focus={int(i) for i in sys.argv[1:]}
    ids=[x['no']for x in cat if x['state']!='MISSING' and (not focus or x['no'] in focus)]
    require(ids and (not focus or set(ids)==focus),'编号不存在或缺包')
    with concurrent.futures.ProcessPoolExecutor(3)as pool:
        rs=[]
        for v in pool.map(run3,itertools.repeat(fn),ids):
            rs.append(v)
            if focus or len(rs)%40==0 or v['state']=='ERROR':print(v['no'],v['state'],flush=True)
    if any(x['state']=='ERROR' for x in rs):raise SystemExit(2)
    if not focus:
        rs.extend(sub(x,'no uid state')for x in cat if x['state']=='MISSING')
        write(L3/file,sorted(rs,key=lambda x:x['no']))
    print(sum((Counter(a.get('stats'))for a in rs),Counter()))
if __name__=='__main__':batch3(scan3,'重读清单.json')
