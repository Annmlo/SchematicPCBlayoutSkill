"""Read EPRU streams without flattening their document, library or record identities."""
import json,hashlib,zipfile,math,re
from collections import Counter,defaultdict
from capture import ROOT,OUT,RAW,TEMP,LIB,read,rawpath
INDEX=OUT/'工程档案'
DESIGN=('SCH_PAGE','PCB')
def path(n):return INDEX/f'{n:03}.json'
def write(p,v):
    if not p.resolve().is_relative_to(ROOT):raise ValueError(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    q=p.with_suffix(p.suffix+'.part')
    q.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False),'utf8')
    q.replace(p)
def sha(data):return hashlib.sha256(data).hexdigest()
def entry(z):
    a=[n for n in z.namelist() if n.lower().endswith('.epru')]
    if len(a)!=1:raise ValueError(a)
    return a[0]
def split(line):
    h,sep,v=line.partition(b'||')
    if not sep:raise ValueError(repr(line[:100]))
    try:head=json.loads(h)
    except json.JSONDecodeError:
        s=line.decode('utf8')
        head,k=json.JSONDecoder().raw_decode(s)
        if s[k:k+2]!='||':raise ValueError(k)
        v=s[k+2:].encode()
    v=v.rstrip(b'\r\n')
    if not v.endswith(b'|'):
        json.loads(v)  # Final CONFIG often has no delimiter.
        return head,v
    return head,v[:-1]
def key(h,k):
    i=h.get('id')
    if isinstance(i,(dict,list)):i=json.dumps(i,ensure_ascii=False)
    return h['type'],str(i) if i is not None else '@'+str(k)
def unpack(s):
    if isinstance(s,str) and s.startswith('['):
        try:
            v=json.loads(s)
            if isinstance(v,list):return v
        except ValueError:pass
    return []
def selected(z,doc):
    with z.open(entry(z)) as f:
        f.seek(doc['offset'])
        for k in range(doc['first'],doc['last']+1):
            line=f.readline()
            h,b=split(line)
            yield k,h,json.loads(b) if b else None
def active(rows):
    records={}
    for k,h,v in rows:
        p=key(h,k)
        if v is None:records.pop(p,None)
        else:records[p]=(k,h,v)
    return records
def lookup(rows):
    attrs=defaultdict(dict);parts={};pads=defaultdict(list)
    for (t,i),(k,h,v) in rows.items():
        if not isinstance(v,dict):continue
        if t=='ATTR':attrs[v.get('parentId')][v.get('key')]=v
        if t=='COMPONENT':parts[i]=v
        if t=='PAD_NET':
            u=unpack(i)
            if len(u)>1:pads[u[1]].append([*u[2:],v.get('padNet')])
    return attrs,parts,pads
def values(v,a):
    props=dict(v.get('attrs') or {})
    props.update({k:b.get('value') for k,b in a.items()})
    return props
def num(v):return type(v) in (int,float)
def copper(layer):return layer in (1,2) or (num(layer) and 15<=layer<=46)
def direction(v):
    dx,dy=abs(v['startX']-v['endX']),abs(v['startY']-v['endY'])
    return ('点' if dx+dy<1e-6 else '横' if dy<1e-6 else '竖' if dx<1e-6 else '45°' if abs(dx-dy)<0.001 else '其他'),math.hypot(dx,dy)
def runs(parts):
    # Runs on rows and columns, preserving exceptions and actual member identities.
    out=[]
    for axis in (0,1):
        lines=defaultdict(list)
        for r in parts:
            if not all(num(x) for x in r[2:4]):continue
            prefix=re.sub(r'\d+[A-Za-z]?$','',r[0])
            lines[(r[5],prefix,round(r[3-axis],3))].append(r)
        for (layer,pre,base),g in lines.items():
            g.sort(key=lambda x:x[2+axis])
            start=0
            for j in range(2,len(g)+1):
                step=g[j-1][2+axis]-g[j-2][2+axis]
                if j!=len(g) and abs(g[j][2+axis]-g[j-1][2+axis]-step)<0.003:continue
                if j-start>=3 and step>0.002:
                    out.append(dict(vary='XY'[axis],fixed=base,layer=layer,start=g[start][2+axis],
                                    pitch=round((g[j-1][2+axis]-g[start][2+axis])/(j-start-1),5),
                                    refs=[x[0] for x in g[start:j]]))
                start=j-1
    return sorted(out,key=lambda x:-len(x['refs']))
def measure(rows,pcb):
    attrs,parts,pads=lookup(rows)
    placements=[];styles=Counter();offsets=Counter();dirs=Counter();widths=Counter()
    holes=Counter();rot=Counter();lay=Counter();nets=defaultdict(Counter)
    spans=defaultdict(float);texts=[];layers={}
    for i,v in parts.items():
        a=values(v,attrs[i]);ref=a.get('Designator')
        if not ref:continue
        x,y=v.get('x'),v.get('y')
        layer=v.get('layerId');angle=v.get('angle',v.get('rotation'))
        p=[str(ref),i,x,y,angle,layer,v.get('isMirror'),a.get('Unique ID'),a.get('Device'),a.get('Footprint'),a.get('Symbol'),a.get('Value')]
        placements.append(p)
        rot[str((layer,angle))]+=1
        if num(x) and num(y):
            for field in ('Designator','Value','Name'):
                b=attrs[i].get(field,{})
                if b.get('valueVisible') and num(b.get('x')) and num(b.get('y')):
                    offsets[(field,round(b['x']-x,3),round(b['y']-y,3),b.get('angle',b.get('rotation')))]+=1
    for (t,i),(k,h,v) in rows.items():
        if not isinstance(v,dict):continue
        la=v.get('layerId')
        if t=='LAYER':layers[i]=[v.get('layerName'),v.get('layerType'),v.get('use'),v.get('show'),v.get('locked')]
        if t in ('ATTR','TEXT','STRING'):
            if t=='ATTR' and not (v.get('valueVisible') or v.get('keyVisible')):continue
            styles[(v.get('key',t),la,v.get('fontSize'),v.get('angle',v.get('rotation')),v.get('origin'),v.get('fontFamily'))]+=1
            if t!='ATTR':texts.append([i,la,v.get('x'),v.get('y'),str(v.get('text',v.get('value','')))[:110]])
        if t=='VIA':holes[(v.get('holeDiameter'),v.get('viaDiameter'),v.get('viaType'))]+=1
        if t in ('LINE','VIA','ARC','PAD_NET','FILL','POUR','POURED','POLY','PAD','TEARDROP','REGION','STRING','DIMENSION'):
            net=v.get('netName',v.get('padNet'))
            if not pcb:
                w=attrs.get(v.get('lineGroup'),{})
                net=next((w[key].get('value') for key in ('NET','Name','Global Net Name') if key in w),None)
            if net:nets[str(net)][t]+=1
            if la is not None:lay[(la,t)]+=1
            if t=='LINE' and (not pcb or copper(la)):
                way,length=direction(v);dirs[way]+=1
                if pcb:
                    w=v.get('width')
                    widths[(la,w)]+=1
                    spans[(la,w)]+=length
    def packed(c):return [[*k,n] for k,n in c.most_common()]
    xs=[x[2] for x in placements if num(x[2])];ys=[x[3] for x in placements if num(x[3])]
    return dict(parts=placements,anchors=[min(xs),min(ys),max(xs),max(ys)] if xs and ys else None,
        angles=rot,arrays=runs(placements),notes=texts,styles=packed(styles),offsets=packed(offsets),
        directions=dirs,widths=[[*k,n,round(spans[k],4)] for k,n in widths.most_common()],
        vias=packed(holes),layers=layers,layerUse=packed(lay),network=nets)
def analyze(x):
    p=rawpath(x)
    with zipfile.ZipFile(p) as z:
        fname=entry(z);meta=json.loads(z.read('project2.json'))
        members=[(i.filename,i.file_size,sha(z.read(i))) for i in z.infolist()]
        docs=[];counter=Counter();doc=None;offset=0
        def finish():
            doc.update(last=k-1,size=offset-doc['offset'],counts=counts,sha256=dig.hexdigest())
            if doc['type'] in DESIGN:
                doc.update(active=Counter(t for t,i in data),measure=measure(data,doc['type']=='PCB'))
            docs.append(doc)
        with z.open(fname) as f:
            for k,line in enumerate(f,1):
                h,b=split(line);t=h['type']
                if t=='DOCHEAD' or doc is None:
                    if doc is not None:finish()
                    head=json.loads(b) if t=='DOCHEAD' else {}
                    kind=head.get('docType','PREAMBLE');counter[kind]+=1
                    code={'SCH_PAGE':'S','PCB':'B'}.get(kind,kind+'_')+f'{counter[kind]:02}'
                    doc=dict(code=code,type=kind,uuid=head.get('uuid'),first=k,offset=offset,deleted=0)
                    counts=Counter();dig=hashlib.sha256();data={}
                counts[t]+=1;dig.update(line);offset+=len(line)
                if not b:doc['deleted']+=1
                elif doc['type'] not in DESIGN:json.loads(b)
                if t=='META' and b:
                    a=json.loads(b)
                    if isinstance(a,dict):
                        doc.update({q:a[q] for q in ('title','board','schematic','zIndex') if q in a})
                if doc['type'] in DESIGN:
                    item=key(h,k)
                    if b:data[item]=(k,h,json.loads(b))
                    else:data.pop(item,None)
            k+=1;finish()
        assert offset==z.getinfo(fname).file_size
    # Match the earlier illustrated exercises by UUID even if the native stream reorders sheets.
    legacy=list(LIB.glob('*/'+str(x['no']).zfill(2)+'_*/图面数据.json'))
    if len(legacy)==1:
        prev=read(legacy[0])
        if prev['uuid']==x['uid']:
            for kind,tag in [('SCH_PAGE','S'),('PCB','B')]:
                old=[v['doc'] for v in prev['docs'] if v['pcb']==(tag=='B')]
                now=[v for v in docs if v['type']==kind]
                if Counter(old)==Counter(v['uuid'] for v in now) and len(set(old))==len(old):
                    for v in now:v['code']=tag+str(old.index(v['uuid'])+1).zfill(2)
    tree={d['uuid']:d for d in docs if d['uuid']}
    for d in docs:
        if d['type']=='SCH_PAGE':d['board']=tree.get(d.get('schematic'),{}).get('board')
        if d['type'] in DESIGN:d['boardTitle']=tree.get(d.get('board'),{}).get('title')
    return dict(**{**x,'name':meta.get('title') or x['name']},sourceSHA=sha(p.read_bytes()),version=meta.get('editorVersion'),
                members=members,docs=docs,counts=counter,records=k-1)
