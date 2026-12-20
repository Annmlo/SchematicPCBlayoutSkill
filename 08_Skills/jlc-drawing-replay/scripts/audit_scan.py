"""Read-only independent reconciliation of EPRU facts with layer 1..6 evidence."""
from visual_measure import *
import datetime as dt
L7=OUT/'第七层_自检与纠错'
def result7(n):return L7/'逐项核验'/f'{n:03}.json'
def stream7(x,lib):
    with zipfile.ZipFile(rawpath(x)) as z:
        main=entry(z);idx={k:(size,digest)for k,size,digest in x['members']}
        require(len(idx)==len(z.infolist()) and set(idx)==set(z.namelist()),'成员集合')
        for item in z.infolist():
            size,digest=idx[item.filename];require(item.file_size==size,'成员长度')
            if item.filename!=main:require(sha(z.read(item))==digest,'成员摘要')
        digest=hashlib.sha256();pos=0
        with z.open(main) as f:
            for q in x['docs']:
                require(q['offset']==f.tell() and q['first']==pos+1,'文档起点')
                b=f.read(q['size']);digest.update(b);require(sha(b)==q['sha256'],'文档摘要')
                if q['type'] in DESIGN or q['type']=='FOOTPRINT':
                    rows={}
                    for line in io.BytesIO(b):
                        pos+=1
                        if q['type']=='FOOTPRINT' and b'"PAD"' not in line[:96]:continue
                        h,a=split(line);t,i=key(h,pos)
                        if a:rows[t,i]=(pos,json.loads(a))
                        else:rows.pop((t,i),None)
                    if q['type']=='FOOTPRINT':
                        for (t,i),(k,v)in rows.items():
                            if t=='PAD':lib[k]=(q['uuid'],v)
                    else:
                        require(Counter(t for t,i in rows)==Counter(q['active']),'有效行数')
                        yield q,rows
                else:pos+=b.count(b'\n')+int(bool(b)and not b.endswith(b'\n'))
                require(pos==q['last'],'文档末行')
            require(not f.read(1)and pos==x['records']and digest.hexdigest()==idx[main][1],'主成员')
def projected(x,y,z,a,b):
    # Rotation is evaluated via complex multiplication, independent of layer 4.
    import cmath
    r=complex(x,y)+complex(a,b)*cmath.exp(1j*math.radians(z or 0))
    return [round(r.real,5),round(r.imag,5)]
def compare(code,expected,actual,empty='N/A'):
    def index(seq):
        out={}
        for r in seq:
            require(r[0] not in out,('重复键',code,r[0]));out[r[0]]=r[1:]
        return out
    left=index(expected);right=index(actual)
    bad=[k for k in left if k not in right or left[k]!=right[k]]+[k for k in right if k not in left]
    chosen=next(iter(left),None)
    return dict(check=code,state='FAIL' if bad else 'PASS' if left else empty,expected=len(left),actual=len(right),mismatch=len(bad),
       sample=[chosen,left[chosen]]if chosen is not None else None,issues=[[k,left.get(k),right.get(k)]for k in bad[:5]],rows=bad)
def join7(x,fn):
    a=read(fn(x['no']));require(all(x[z]==a[z]for z in ('sourceSHA','uid','no')),fn.__name__+' 版本')
    items=a.get('docs',a.get('pages',[])+a.get('boards',[]))
    types={'SCH_PAGE'}if fn in (scene,report)else {'PCB'}if fn in (raw,plan,data,file5)else set(DESIGN)
    orig={p['code']:p for p in x['docs']if p['type']in types}
    require(len(items)==len(orig) and {p['code'] for p in items}==set(orig),fn.__name__+' 文档覆盖')
    for p in items:
        q=orig[p['code']]
        require(p['uuid']==q['uuid'] and (fn==mfile or p.get('board')==q.get('board')) and ('sha256'not in p or p['sha256']==q['sha256']),fn.__name__+' 文档身份')
    return {p['code']:p for p in items}
def examine7(q,rr,layers,lib):
    c=q['code'];pcb=q['type']=='PCB';a,b,sc,rp,sp,pl,pt,rt,vi,me=[t.get(c)for t in layers]
    checks=[];notes={};rec=defaultdict(list)
    for (t,i),(k,v) in rr.items():
        if isinstance(v,dict):rec[t].append((k,i,v))
    def test(code,exp,obs,empty='N/A'):checks.append(compare(code,exp,obs,empty))
    if not pcb:
        wires={i for k,i,v in rec['WIRE']}
        test('1-WIRE',([k,i]for k,i,v in rec['WIRE']),([p['line'],i]for i,p in a['wires'].items()))
        test('2-SEG',([k,v['lineGroup'],*[round(v[j],5) for j in ('startX','startY','endX','endY')]]for k,i,v in rec['LINE']if v.get('lineGroup')in wires),sc['segments'])
        test('2-RECT',([k,i,v.get('rotation'),v.get('strokeWidth'),rect(v)]for k,i,v in rec['RECT']),([t['line'],t['id'],t['angle'],t['width'],t['box']]for t in sc['rects']))
        ids={p['id']for p in a['parts']}
        test('2-PART',([k,i,v.get('x'),v.get('y'),v.get('rotation')or 0,bool(v.get('isMirror'))]for k,i,v in rec['COMPONENT']if i in ids),([p['line'],p['id'],p['x'],p['y'],p['angle']or 0,bool(p['mirror'])]for p in sc['components']))
        notes.update(form=rp.get('mode'),parts=len(ids),titleHits=len(rp.get('titleHits')or []))
    else:
        pads={}
        for k,i,v in rec['PAD_NET']:
            parts=unpack(i)
            if len(parts)>=3:pads[k]=[parts[1],val(parts[2]),val(v.get('padNet'))]
        test('1-PAD',([k,*p]for k,p in pads.items()),([k,i,no,net]for i,no,net,k,*_ in a['pads']))
        test('1-NET',([k,*p]for k,p in pads.items()),([p['line'],p['id'],p['pad'],p['net']]for p in b['pins']))
        notes['pinStates']=dict(Counter(p['state'] for p in b['pins']))
        test('3-LAYER',([k,v.get('layerId') if v.get('layerId')is not None else (unpack(i)+[None,None])[1],v.get('layerType'),v.get('use')] for k,i,v in rec['LAYER']),([k,l,name,use]for k,l,name,use,*_ in sp['layers']))
        test('3-SHAPE',([k,t,i,v.get('layerId'),v.get('path'),v.get('width'),*[v.get(z)for z in ('startX','startY','endX','endY','angle')]]for t in ('LINE','ARC','POLY','FILL','REGION') for k,i,v in rec[t] if t=='REGION'or v.get('layerId')in (11,12,47)),([p['line'],p['type'],p['id'],p.get('layerId'),p.get('path'),p.get('width'),*[p.get(z)for z in ('startX','startY','endX','endY','angle')]] for p in sp['figures']))
        outline=pl['outline'];notes.update(outline=outline.get('mode'),bounds=outline.get('bounds'),panel=pt['panel'],unresolved=sum(len(p['unresolved']) for p in pt['objects'].values()))
        test('4-POSE',([k,i,*[v.get(z)for z in ('x','y','layerId','angle','locked')]]for k,i,v in rec['COMPONENT']),([o['line'],i,*[o.get(z) for z in ('x','y','layerId','angle','locked')]]for i,o in pt['objects'].items()))
        expected=[];obs=[];mapped=[]
        for i,o in pt['objects'].items():
            _,v=rr['COMPONENT',i]
            for p in o['pads']:
                k=p['row'];fp,pad=lib[p['lib']];point=projected(v['x'],v['y'],v.get('angle'),pad['centerX'],(-1 if v['layerId']==2 else 1)*pad['centerY'])
                expected.append([k,*pads[k],point,fp,str(pad.get('num'))])
                obs.append([k,i,p['pin'],p['net'],p['at'],o['foot'],p['pin']]);mapped.append([k,i,p['pin'],p['net'],p['at']])
        confirmed=[[p['line'],p['id'],p['pad'],p['net']]for p in b['pins']if p['net'] and p['state']in ('BOTH','GROUP')]
        pending=[[k,i,pin,net]for i,o in pt['objects'].items()for pin,net,k,count in o['unresolved']]
        test('4-COVER',confirmed,[p[:4]for p in mapped]+pending)
        notes['examples']={}
        for p in b['pins']:
            notes['examples'].setdefault(p['state'],sub(p,'line ref id pad net state page obj labels'))
        if pending:notes['pendingExample']=pending[0]
        test('4-PIN',expected,obs,'UNKNOWN' if pads else 'N/A')
        test('5-END',mapped,([p[5],p[0],p[2],net,p[4]]for net,t in rt['nets'].items()for p in t['pads']))
        test('5-TRACK',([k,i,v.get('netName')or '',v.get('layerId'),v.get('width'),v['startX'],v['startY'],v['endX'],v['endY'],(v.get('angle')or 0)if t=='ARC'else None]for t in ('LINE','ARC')for k,i,v in rec[t] if v.get('layerId')in (1,2,*range(15,47))),([p[0],p[1],net,*p[2:9]]for net,t in rt['nets'].items()for p in t['tracks']))
        test('5-VIA',([k,i,v.get('netName')or '',v['centerX'],v['centerY'],v.get('holeDiameter'),v.get('viaDiameter')]for k,i,v in rec['VIA']),([p[0],p[1],net,*p[2:6]] for net,t in rt['nets'].items()for p in t['vias']))
    def fields(v):return [v.get(j) for j in 'parentId key value text x y angle rotation fontSize strokeWidth origin align mirror keyVisible valueVisible fontFamily reverse italic bold fontWeight color'.split()]
    txt=[]
    for t in (('ATTR','STRING')if pcb else ('ATTR','TEXT')):
        for k,i,v in rec[t]:
            if pcb and v.get('layerId')not in (3,4):continue
            txt.append([k,i,t,v.get('layerId')if pcb else 0,t!='ATTR'or bool(v.get('keyVisible')or v.get('valueVisible')),*fields(v)])
    test('6-TEXT',txt,([p['line'],p['id'],p['type'],p['layer'],p['show'],*fields(p)]for p in vi['labels']))
    visible={p['line']:p for p in vi['labels']if p['placed']and p['show']and caption(p).strip()}
    test('6-COUNT',[[q['first'],len(visible)]]if txt else [],[[q['first'],me['count']]]if txt or me['count']else [])
    axis=[];reported=[];lookup7={p['line']:p for p in vi['labels']}
    for j,g in enumerate(me['align']):
        z=g['axis'];zz='y'if z=='x'else 'x';ts=[lookup7[k]for k in g['rows']]
        axis.append([j,sorted(set(rnd(t[z])for t in ts)),[rnd(t[zz]-s[zz])for s,t in zip(ts,ts[1:])]])
        reported.append([j,[g['c']],g['gaps']])
    test('6-AXIS',axis,reported)
    notes.update(visible=len(visible),hiddenRef=sum(p['role']=='位号'and not p['show']for p in vi['labels']))
    for r in checks:
        if r['sample'] and r['check']=='3-SHAPE':r['sample'][1][3]='见原行'
    return dict(**sub(q,'code uuid board sha256 title first last'),notes=notes,checks=checks)
def audit(n,drill=None):
    x=load(n);lib={};layers=[join7(x,fn)for fn in (base,graph,scene,report,raw,plan,data,file5,f6,mfile)]
    jobs=list(stream7(x,lib));reports=[examine7(q,r,layers,lib) for q,r in jobs]
    if drill:drill(x,jobs,layers,lib,reports)
    stats=Counter(t['state']for d in reports for t in d['checks'])
    write(result7(n),dict(**sub(x,'no uid name group sourceSHA records'),docs=reports,stats=stats))
    return dict(no=n,state='READ',sourceSHA=x['sourceSHA'],stats=stats)
if __name__=='__main__':
    result7(0).parent.mkdir(exist_ok=True,parents=True)
    cat=read(OUT/'目录.json');ids=list(map(int,sys.argv[1:]))or [a['no'] for a in cat if a['state']!='MISSING']
    with concurrent.futures.ProcessPoolExecutor(3)as pool:rs=list(pool.map(run3,itertools.repeat(audit),ids))
    errors=[a['no']for a in rs if a['state']!='READ']
    total=sum((Counter(a['stats']) for a in rs if a['state']=='READ'),Counter())
    print(total,'errors',errors)
    require(not errors,'读取失败')
    if not sys.argv[1:]:write(L7/'重读清单.json',dict(time=dt.datetime.now().astimezone().isoformat(),entries=rs+[sub(a,'no state uid')for a in cat if a['state']=='MISSING'],stats=total))
    if total['FAIL']:sys.exit(2)
