"""Approximate geometry in native mil. +Y points up, both sides seen from the top."""
from space_scan import *
import shapely as sh
from shapely.geometry import Polygon,Point,LineString,box,MultiLineString
from shapely.ops import linemerge
from shapely.affinity import rotate
MM=.0254
def rnd(x):return round(float(x),5)
def xy3(p):return [rnd(i)for i in p]
def bb(poly):return xy3(poly.bounds) if poly is not None and not poly.is_empty else None
def arc(start,end,degrees):
    x,y=start;u,v=end
    if start==end or not degrees or abs(degrees)>=360:raise ValueError('弧段退化')
    angle=math.radians(degrees);t=.5/math.tan(angle/2)
    a=(x+u)/2-(v-y)*t;b=(y+v)/2+(u-x)*t;rad=math.hypot(x-a,y-b)
    n=max(2,math.ceil(abs(angle)/min(math.pi/45,math.sqrt(.16/max(rad,.01)))))
    require(n<10000,'异常弧长')
    p=math.atan2(y-b,x-a)
    return [(a+rad*math.cos(p+angle*i/n),b+rad*math.sin(p+angle*i/n))for i in range(1,n)]+[end]
def points(path):
    p=path
    if p[0]=='R':
        x,y,w,h=p[1:5];a=p[5] if len(p)>5 else 0;r=p[6] if len(p)>6 else 0
        require(w>0 and h>0 and (r or 0)>=0 and len(p)<=7,'矩形')
        r=min(r or 0,w*.5,h*.5)
        if r:
            q=box(x+r,y-h+r,x+w-r,y-r).buffer(r,quad_segs=32)
        else:q=box(x,y-h,x+w,y)
        if a:q=rotate(q,a,origin=(x,y))
        return list(q.exterior.coords)
    if p[0]=='CIRCLE':
        require(len(p)==4 and p[3]>0,'圆')
        return list(Point(*p[1:3]).buffer(p[3],quad_segs=64).exterior.coords)
    require(all(num(k) for k in p[:2]),'起点')
    out=[tuple(p[:2])];i=2
    while i<len(p):
        op=p[i]
        if op=='L':i+=1
        if op in ('ARC','CARC'):
            end=(p[i+2],p[i+3]);out.extend(arc(out[-1],end,p[i+1]));i+=4
        else:
            require(num(p[i]) and num(p[i+1]),'线段')
            end=(p[i],p[i+1]);i+=2
            if end!=out[-1]:out.append(end)
    require(len(out)>=2,'单点')
    return out
def paths(a):
    p=a.get('path') or []
    if not p:return []
    try:return [points(s)for s in (p if isinstance(p[0],list)else [p])]
    except (ValueError,TypeError,IndexError,OverflowError):return []
def loops(ss):
    lines=linemerge(MultiLineString(ss))
    out=[];broken=0
    for line in sh.get_parts(lines):
        if not line.is_ring or line.length<=0:broken+=1;continue
        q=Polygon(line)
        if not q.is_valid or not q.area:broken+=1;continue
        out.append(q)
    return sorted(out,key=lambda x:-x.area),broken
def outline(b):
    figs=[f for f in b['figures']if f.get('layerId')==11 and f['type']!='REGION']
    status='EXACT_JOIN';ss=[];fails=[];ambig=[]
    for f in figs:
        z=paths(f)
        if not z:fails.append(f['line'])
        if 'CARC' in str(f.get('path')) or any(p[0]=='R' and len(p)>5 and p[5]for p in ([f['path']] if f.get('path') and not isinstance(f['path'][0],list) else [])):ambig.append(f['line'])
        ss.extend(z)
    v=dict(rows=[f['line']for f in figs],failed=fails,uncertain=ambig,mode='UNKNOWN',bounds=None,areaMM2=None,rings=[],loose=[],sizeMM=None)
    if not ss:return v,None
    v['bounds']=extent(t for s in ss for t in s)
    rings,bad=loops(ss)
    if bad:
        degree=Counter(p for s in ss for p in (s[0],s[-1]))
        v['unpaired']=[xy3(p) for p,c in degree.items() if c%2]
        v['branch']=[xy3(p) for p,c in degree.items() if c>2]
    if bad and not fails:
        # Recover overlapping/duplicated outline edges only as an explicitly distinct candidate.
        merged=sh.node(MultiLineString(ss))
        r,g=loops([list(t.coords)for t in sh.get_parts(merged)])
        if r and not g:rings=r;bad=g;status='DEDUP'
    if bad and not fails:
        # Permit only visible, explicitly reported near-joins for descriptive measurements.
        for tol in (.001,.01,.1):
            ends=[];trial=[]
            for s in ss:
                p=list(s)
                for j in (0,-1):
                    hit=next((k for k in ends if math.dist(p[j],k)<=tol),None)
                    if hit is not None:p[j]=hit
                    else:ends.append(p[j])
                if len(set(p))>=2:trial.append(p)
            if len(trial)!=len(ss):continue
            r,g=loops(trial)
            if r and not g:rings=r;bad=g;status='NEAR_'+str(tol);break
    if not rings or bad or fails:
        v.update(mode='OPEN',loose=[[xy3(p)for p in s]for s in ss]);return v,None
    v['rings']=[[xy3(x) for x in r.exterior.coords]for r in rings]
    if not all(rings[0].contains_properly(p) for p in rings[1:]) or any(x.intersects(y)for x,y in itertools.combinations(rings[1:],2)):
        v['mode']='MULTI';return v,None
    q=Polygon(rings[0].exterior,[p.exterior for p in rings[1:]])
    if not q.is_valid:v['mode']='OPEN';return v,None
    x,y,u,w=q.bounds
    v.update(mode='ARC_CHECK' if ambig else status,bounds=bb(q),areaMM2=rnd(q.area*MM**2),sizeMM=xy3([(u-x)*MM,(w-y)*MM]))
    return v,q
def convert(o):
    a=math.radians(o.get('angle') or 0);c,s=math.cos(a),math.sin(a);yflip=-1 if o.get('layerId')==2 else 1
    return lambda x,y:(o['x']+x*c-y*yflip*s,o['y']+x*s+y*yflip*c)
def rectpts(x,y,w,h,ang):
    t=math.radians(ang or 0);c,s=math.cos(t),math.sin(t)
    return [(x+i*c-j*s,y+i*s+j*c) for i,j in itertools.product((-w/2,w/2),(-h/2,h/2))]
def aperture(p,trans,parent,holes):
    k,no,l,x,y,a,body,hole,plated,ox,oy,rel,special=p
    if not num(x) or not num(y):return [],False
    if hole:
        holes.append(dict(id=parent,line=k,pin=no,at=xy3(trans(x,y)),shape=hole,plated=plated))
    if not isinstance(body,dict)or not num(body.get('width'))or not num(body.get('height')):return [trans(x,y)],False
    pts=rectpts(x,y,body['width'],body['height'],a)
    return [trans(*p)for p in pts],not (ox or oy or special or rel)
def region(r,trans,parent=None):
    geom=[[xy3(trans(x,y))for x,y in s]for s in paths(r)]
    return dict(**sub(r,'id type layerId line prohibitType regionType netName'),owner=parent,geometry=geom)
def measure3(n):
    d=read(raw(n));src=read(path(n));require(src['sourceSHA']==d['sourceSHA'] and src['uid']==d['uid'],'版本')
    bs=[];stats=Counter();first=read(graph(n))
    for b in d['boards']:
        out,q=outline(b);holes=[];parts=[];regions=[];reservations=[];zones=defaultdict(list)
        if q is not None:sh.prepare(q)
        def record(r,trans=lambda x,y:(x,y),owner=None):
            if r['type']=='REGION':regions.append(region(r,trans,owner))
            elif r.get('layerId') in (11,12,47):reservations.append(region(r,trans,owner))
        for r in b['figures']:
            if r.get('layerId')!=11 or r['type']=='REGION':record(r)
        for i,net,p in b['pad']:aperture(p,lambda x,y:(x,y),None,holes)
        for o in b['objects']:
            tr=convert(o);lib=d['libs'].get(o['foot'],{});body=[];pads=[];ok=True
            for a in lib.get('geometry',[]):
                if a.get('layerId')==48:body.extend(tr(*p) for s in paths(a) for p in s)
                else:record(a,tr,o['id'])
            for pad in lib.get('pads',[]):
                pts,plain=aperture(pad,tr,o['id'],holes);pads.extend(pts);ok=ok and plain
            bb1=extent(body);bb2=extent(pads);ex=extent(body+pads)
            at=Point(o['x'],o['y']);inside_=bool(q.covers(at))if q is not None else None
            edge=distance=norm=None
            if q is not None:
                x,y,u,w=q.bounds
                norm=xy3([(o['x']-x)/(u-x),(o['y']-y)/(w-y)])
                distance=rnd(q.boundary.distance(at))
                pt=sh.shortest_line(at,q.boundary)
                if not pt.is_empty:edge=xy3(pt.coords[-1])
            picked=sub(o,'ref id model line x y layerId angle locked kind sources match')
            picked.update(body=xy3(bb1) if bb1 else None,padBox=xy3(bb2) if bb2 else None,span=xy3(ex) if ex else None,footName=lib.get('title'),padSimple=bool(pads) and ok,
                norm=norm,inside=inside_,edge=edge,edgeDist=distance,confirmedCount=len(o['confirmed']),
                projectedOut=bool(not q.covers(box(*ex))) if ex and q is not None else None)
            parts.append(picked)
            for s,j,line,confirmed in o['sources']:
                if line is not None and confirmed:zones[s,line].append(picked)
        def group(vs):
            a={c['id']:c for c in vs};pts=[(c['x'],c['y']) for c in a.values()]
            return dict(ids=list(a),bounds=extent(pts),sides=Counter(str(c['layerId'])for c in a.values()),
                        center=xy3([statistics.mean(x) for x in zip(*pts)]),inside=all(c['inside'] for c in a.values()) if q is not None else None)
        blocks=[dict(page=s,line=k,**group(v)) for (s,k),v in zones.items()]
        mod=next(x for x in first['boards'] if x['uuid']==b['uuid'])
        byid={c['id']:c for c in parts}
        # Preserve actual L1 confirmed nets and physical sides, without inferring a route or current.
        ports=[]
        for k,v in mod['nets'].items():
            pins=[mod['pins'][j]for j in v];ids=sorted({p['id']for p in pins if p['state'] in ('BOTH','GROUP') and p['id'] in byid})
            if len(ids)<2:continue
            tags=sorted(set((s,line)for i in ids for s,j,line,yes in byid[i]['sources']if line and yes))
            ports.append(dict(net=k,kind=netclass(k),zones=tags,**group([byid[i]for i in ids])))
        occupancy={}
        if q is not None:
            faces=[]
            for face in (1,2):
                objs=[a for a in parts if a['ref'] and a.get('layerId')==face]
                rects=[box(*a['span'])for a in objs if a['span']and area(a['span'])>0]
                geom=sh.union_all(rects).intersection(q)
                faces.append(geom)
                occupancy[str(face)]=dict(refs=len(objs),rectangles=len(rects),fraction=rnd(geom.area/q.area),
                  inFrame=sum(bool(o['inside'])for o in objs),outsideProjection=sum(bool(o['projectedOut'])for o in objs))
            occupancy['overlap']=rnd(faces[0].intersection(faces[1]).area/q.area)
        labels=Counter(str(o.get('layerId')) for o in parts if o['ref'])
        regcount=sum('COMPONENT'in (a.get('prohibitType') or []) for a in regions)
        used=[i[1]for i in b['layers']if i[3]and copper(i[1])]
        panel=any(v.get('on') for k,v in b['panel'])
        stat=Counter(boards=1,withRefs=int(bool(labels)),both=int(bool(labels['1'] and labels['2'])),top=labels['1'],bottom=labels['2'],
            closed=int(q is not None),exact=int(out['mode']=='EXACT_JOIN'),holes=len(holes),regions=len(regions),componentZones=regcount,
            withKeep=int(regcount>0),markers=len(reservations),withMechanical=int(bool(b['mechanical'])),panels=int(panel),
            withZones=int(bool(blocks)),zones=len(blocks),mixedZones=sum(len(g['sides'])>1 for g in blocks),nets=len(ports),
            crossZone=sum(len(v['zones'])>1 for v in ports),bodies=sum(bool(c['body']) for c in parts),spans=sum(bool(c['span'])for c in parts),
            locks=sum(bool(c.get('locked'))for c in parts),outside=sum(c['inside'] is False for c in parts))
        stats.update(stat)
        bs.append(dict(**sub(b,'code title board boardTitle uuid sha256 first last'),outline=out,layers=used,objects=parts,
            occupancy=occupancy,blocks=blocks,nets=ports,holes=holes,regions=regions,markers=reservations,panel=panel,stats=stat))
    write(plan(n),dict(**sub(d,'no uid name group sourceSHA'),boards=bs,stats=stats))
    return dict(no=n,state='MEASURED',sourceSHA=d['sourceSHA'],stats=stats)
if __name__=='__main__':batch3(measure3,'量测清单.json')
