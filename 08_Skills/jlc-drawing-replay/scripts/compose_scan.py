"""Read-only second pass on the original EPRO2 streams, joined by source SHA and object identity."""
from circuit_scan import *
from circuit_graph import netclass
from datetime import datetime
import statistics
L2=OUT/'第二层_原理图构图'
def scene(n):return L2/'图面底稿'/f'{n:03}.json'
def report(n):return L2/'构图量测'/f'{n:03}.json'
def require(ok,msg):
    if not ok:raise ValueError(str(msg))
def extent(pts):
    pts=[(x,y) for x,y in pts if num(x) and num(y)]
    if not pts:return None
    xs,ys=zip(*pts)
    return [min(xs),min(ys),max(xs),max(ys)]
def corners(b):
    return [(x,y) for x in (b[0],b[2]) for y in (b[1],b[3])] if b else []
def area(b):return (b[2]-b[0])*(b[3]-b[1]) if b else 0
def inside(b,x,y):return bool(b and num(x) and num(y) and b[0]<=x<=b[2] and b[1]<=y<=b[3])
def contains(a,b):return bool(a and b and inside(a,b[0],b[1]) and inside(a,b[2],b[3]))
def rect(v):
    b=[v.get(k) for k in ('dotX1','dotY1','dotX2','dotY2')]
    return extent(corners(b)) if all(num(x) for x in b) else None
def transform(b,p,invert=False):
    # PART.BBOX uses local +Y upward, symbol geometry and page use +Y down.
    return extent([at(p,(x,-y if invert else y),1 if (p.get('rotation') or 0)%180==90 else 0) for x,y in corners(b)])
def documents(d):
    with zipfile.ZipFile(rawpath(d)) as z:
        name=entry(z)
        for fn,sz,dig in d['members']:
            if fn!=name:require(sha(z.read(fn))==dig,fn)
        with z.open(name) as f:
            pos=0
            for q in d['docs']:
                require(f.tell()==q['offset'] and pos+1==q['first'],q['code'])
                raw=f.read(q['size'])
                require(sha(raw)==q['sha256'],q['uuid'])
                rows={}
                if q['type'] in ('SCH_PAGE','DEVICE','SYMBOL'):
                    for line in io.BytesIO(raw):
                        pos+=1
                        if q['type']=='DEVICE' and b'"META"' not in line[:90]:continue
                        if q['type']=='SYMBOL' and not any(t in line[:90] for t in (b'"PART"',b'"RECT"')):continue
                        h,b=split(line);it=key(h,pos)
                        if b:rows[it]=(pos,h,json.loads(b))
                        else:rows.pop(it,None)
                    yield q,rows
                else:pos+=raw.count(b'\n')+int(bool(raw) and not raw.endswith(b'\n'))
                require(pos==q['last'],q['code'])
            require(not f.read(1) and pos==d['records'],'尾行')
def parse_lib(q,rr):
    boxes={};frames=[]
    for (t,i),(k,h,v) in rr.items():
        if t=='PART':
            b=v.get('BBOX')
            if isinstance(b,list) and len(b)==4 and all(num(x) for x in b):boxes[i]=(k,b)
        if t=='RECT' and not v.get('rotation') and rect(v):frames.append([k,v.get('groupId'),rect(v)])
    return (q.get('title') or '',boxes,frames)
def shape(lib,c,v):
    title,boxes,frames=lib.get(c['symbol'],('',{},[]))
    p=v.get('partId') or ''
    k,box=boxes.get(p,next(iter(boxes.values())) if len(boxes)==1 else (None,None))
    return k,transform(box,v,True),title,frames
def getpaper(c,v,k,box,title,frames,keys):
    rects=[[line,group,transform(b,v)] for line,group,b in frames]
    border=sorted([x for x in rects if x[1] and x[2] and area(x[2])>0],key=lambda x:-area(x[2]))
    outer=border[0][2] if border else box
    nested=next((x for x in border[1:] if contains(outer,x[2]) and area(x[2])<area(outer)),None)
    inner=nested[2] if nested else None
    sub=[x for x in rects if not x[1] and inner and contains(inner,x[2]) and 0<area(x[2])<area(inner)]
    block=sub[0] if len(sub)==1 else None
    marks={i:z.get('value') for i,z in keys.items() if i in ('Width','Height','Blade Width','Page Size','Border','Title Block Position','Title Block')}
    mode='RECT' if inner else 'UNKNOWN'
    if not inner:outer=None
    if not inner and len(rects)>=2:
        ordered=sorted(rects,key=lambda x:-area(x[2]))
        a,b=ordered[0][2],ordered[1][2]
        if contains(a,b) and area(a)>0 and .83<area(b)/area(a)<1:
            outer=a;inner=b;mode='NESTED'
            extra=[x for x in ordered[2:] if contains(b,x[2]) and x[2][2:]==b[2:]]
            if len(extra)==1:block=extra[0]
    if not inner:
        try:
            w,h,m=(float(marks[i]) for i in ('Width','Height','Blade Width'))
            if 0<m<min(w,h)*.1 and all(map(math.isfinite,(w,h,m))) and str(marks.get('Border'))=='1':
                outer=transform([0,-h,w,0],v);inner=transform([m,m-h,w-m,-m],v);mode='ATTRIBUTE'
        except (KeyError,ValueError,TypeError):pass
    return dict(model=title or c['model'],id=c['id'],line=c['line'],boxLine=k,libraryBox=box,outer=outer,inner=inner,title=block[2] if block else None,titleLine=block[0] if block else None,rects=rects,marks=marks,mode=mode)
def style(v):
    return {k:v.get(k) for k in ('x','y','rotation','align','fontSize','fontFamily','fontWeight','italic','color')}
def page(q,rr,l1,view,libs,devs,boards):
    attrs,parts,_=lookup(rr);fixed={c['id']:c for c in l1['parts']}
    require(q['uuid']==l1['uuid']==view['uuid'] and q.get('board')==l1['board'],q['code'])
    require(Counter(t for t,i in rr)==Counter(q['active']),q['code'])
    kinds={i:[kind,why] for ref,i,kind,why,model,line in view['members']}
    visible=defaultdict(list);notes=[];rectangles=[];canvas=[];seg=[];other=Counter()
    for (t,i),(k,h,v) in rr.items():
        if t=='ATTR' and (v.get('keyVisible') or v.get('valueVisible')):
            visible[v.get('parentId')].append(dict(line=k,id=i,key=v.get('key'),value=v.get('value'),showKey=v.get('keyVisible'),showValue=v.get('valueVisible'),**style(v)))
        elif t=='TEXT':notes.append(dict(line=k,id=i,text=val(v.get('value',v.get('text'))),**style(v)))
        elif t=='RECT':rectangles.append(dict(line=k,id=i,box=rect(v),angle=v.get('rotation'),color=v.get('strokeColor'),width=v.get('strokeWidth'),stroke=v.get('strokeStyle')))
        elif t=='CANVAS':canvas.append([k,v])
        elif t=='LINE':
            a=xy(v['startX'],v['startY']);b=xy(v['endX'],v['endY'])
            gid=v.get('lineGroup')
            if gid in l1['wires']:seg.append([k,gid,*a,*b])
            else:other['LINE']+=1
        elif t not in ('COMPONENT','WIRE','ATTR','META','DOCHEAD'):other[t]+=1
    components=[];flags=[];sheets=[]
    for i,v in parts.items():
        c=component(i,v,attrs,devs,rr);k,box,title,frames=shape(libs,c,v)
        x,y=v.get('x'),v.get('y')
        if i in fixed:
            a=fixed[i]
            require((a['ref'],a['x'],a['y'],a['line'])==(c['ref'],x,y,c['line']),i)
            pins=[]
            for p in a['pins']:
                hit=p[5] if a['mirror'] and (a['rotation'] or 0)%180==90 else p[4]
                if hit:pins.append([p[0],p[1],p[3],*hit[:4]])
            geo=extent(corners(box)+[(u[3],u[4]) for u in pins])
            components.append(dict(id=i,ref=c['ref'],line=c['line'],part=c['part'],sym=c['symbol'],x=x,y=y,angle=a['rotation'],mirror=a['mirror'],kind=kinds[i][0],value=c['value'],model=c['model'],boxLine=k,body=box,geometry=geo,pins=pins,attrs=visible.pop(i,[])))
        else:
            keyset=attrs[i]
            if 'Title Block' in keyset or 'Page Size' in keyset or re.search('Sheet-Symbol|^图框',title,re.I):
                sheets.append(getpaper(c,v,k,box,title,frames,keyset))
            else:
                net=c['flag'] or c['name']
                if not isinstance(net,str) or net.startswith('='):net=''
                flags.append(dict(line=c['line'],id=i,model=c['model'],net=net,source='Global' if c['flag'] else 'Name',kind=netclass(net),x=x,y=y,angle=v.get('rotation'),mirror=v.get('isMirror'),box=box,attrs=visible.pop(i,[])))
    wires={w:dict(line=r['line'],names=r['names'],attrs=visible.pop(w,[])) for w,r in l1['wires'].items()}
    require(len(components)==len(fixed) and len(wires)==q['active'].get('WIRE',0),q['code'])
    require({(k,w,ax,ay,bx,by) for k,w,ax,ay,bx,by in seg}=={(k,w,ax,ay,bx,by) for w,z in l1['wires'].items() for k,ax,ay,bx,by in z['segments']},'线段不同版')
    data={k:q.get(k) for k in ('uuid','board','boardTitle','title','code','schematic','first','last','sha256','active')}
    data.update(sheets=sheets,components=components,flags=flags,wires=wires,segments=seg,text=notes,rects=rectangles,canvas=canvas,other=other,otherAttrs=dict(visible),boardEvidence=boards)
    return data
def scan(n):
    d=load(n);l1=read(base(n));g=read(graph(n))
    require(d['sourceSHA']==l1['sourceSHA']==g['sourceSHA'] and d['uid']==l1['uid']==g['uid'],'第一层版本不匹配')
    libs={};devs={};todo=[];pages=[];sides=defaultdict(lambda:defaultdict(list))
    for b in g['boards']:
        for p in b['pins']:
            if p.get('page') and p['state'] in ('BOTH','GROUP','CONFLICT','AMBIGUOUS','BLANK_PAD'):
                sides[p['page']][b['code']].append([p['obj'],p['pad'],p['net'],p['state'],p['line']])
    for q,r in documents(d):
        if q['type']=='SYMBOL':libs[q['uuid']]=parse_lib(q,r)
        elif q['type']=='DEVICE':devs[q['uuid']]=device(q,r)
        else:todo.append((q,r))
    stats=Counter()
    for q,r in todo:
        l=next(x for x in l1['docs'] if x['code']==q['code'])
        v=next(x for x in g['pages'] if x['code']==q['code'])
        p=page(q,r,l,v,libs,devs,sides[q['code']])
        pages.append(p)
        stats.update(pages=1,records=q['last']-q['first']+1,withRefs=int(bool(p['components'])),parts=len(p['components']),flags=len(p['flags']),wires=len(p['wires']),segments=len(p['segments']),notes=len(p['text']),rects=len(p['rects']),sheets=len(p['sheets']),body=sum(bool(a['body']) for a in p['components']),pins=sum(len(a['pins']) for a in p['components']),attrs=sum(len(a['attrs']) for a in p['components']),sheetKnown=int(len(p['sheets'])==1 and bool(p['sheets'][0]['inner'])),titleKnown=int(len(p['sheets'])==1 and bool(p['sheets'][0]['title'])))
    pkg={k:d[k] for k in ('no','uid','name','group','sourceSHA','records')}
    pkg.update(pages=pages,stats=stats)
    write(scene(n),pkg)
    return dict(no=n,state='READ',stats=stats,sourceSHA=d['sourceSHA'],records=d['records'])
def run(n):
    try:return scan(n)
    except Exception:
        traceback.print_exc();return dict(no=n,state='ERROR')
def all_items(fn,title):
    cat=read(OUT/'目录.json')
    focus={int(i) for i in sys.argv[1:]}
    ids=[d['no'] for d in cat if d['state']!='MISSING' and (not focus or d['no'] in focus)]
    require(ids and (not focus or set(ids)==focus),'无原包或编号不存在')
    results=[]
    with concurrent.futures.ProcessPoolExecutor(3) as pool:
        for r in pool.map(fn,ids):
            results.append(r)
            if len(results)%30==0 or focus or r['state']=='ERROR':print(r['no'],r['state'],flush=True)
    if any(x['state']=='ERROR' for x in results):raise SystemExit(2)
    if not focus:
        results.extend(dict(no=x['no'],uid=x['uid'],state='MISSING') for x in cat if x['state']=='MISSING')
        write(L2/title,sorted(results,key=lambda x:x['no']))
    print(Counter(x['state'] for x in results));print(sum((Counter(x.get('stats')) for x in results),Counter()))
if __name__=='__main__':all_items(run,'重读清单.json')
