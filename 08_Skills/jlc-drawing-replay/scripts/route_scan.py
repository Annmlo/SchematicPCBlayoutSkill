from place_scan import *
L5=OUT/'第五层_手工布线'
def file5(n):return L5/'逐网证据'/f'{n:03}.json'
def newnet():return dict(tracks=[],vias=[],areas=[],pads=[],extra=[],nodes=[])
def classify(s):
    k,i,l,w,x,y,u,v,a=s;d=math.hypot(u-x,v-y)
    if a is not None:
        if not d or not 0<abs(a)<360:return '未知弧',None
        r=math.radians(abs(a));return '弧',d*r/(2*math.sin(r/2))
    if not d:return '点',0
    if abs(x-u)<=.001:return '竖',d
    if abs(y-v)<=.001:return '横',d
    if abs(abs(x-u)-abs(y-v))<=.001:return '斜45',d
    return '其他斜',d
def touches(p,c,pad,index):
    import bisect
    body=pad[6] or {};w=body.get('width');h=body.get('height');typ=body.get('padType')
    if not (p[3] in (1,2) and w and h and not (pad[9] or pad[10] or pad[12] or pad[7]) and typ in ('RECT','ELLIPSE') and not body.get('radius')):return None
    side=p[3];x,y=p[4];r=math.hypot(w,h)/2
    theta=math.radians((c['angle']or 0)+(pad[5]or 0)*(-1 if c['layerId']==2 else 1))
    co,si=math.cos(theta),math.sin(theta)
    found=set()
    for X,Y,rows in index[side][bisect.bisect_left(index[side],(x-r,)):]:
        if X>x+r:break
        dx=2*((X-x)*co+(Y-y)*si)/w;dy=2*((Y-y)*co-(X-x)*si)/h
        if (max(abs(dx),abs(dy)) if typ=='RECT' else dx*dx+dy*dy)<1:found.update(rows)
    return sorted(found)
def inspectnet(net,stats,board,lib):
    joint=defaultdict(list);count=Counter();total=0;via={(a[2],a[3])for a in net['vias']}
    for s in net['tracks']:
        k,i,l,w,x,y,u,v,a=s
        typ,d=classify(s);count[typ]+=1
        if not d:continue
        total+=d
        for X,Y,U,V in [(x,y,u,v),(u,v,x,y)]:joint[l,X,Y].append((k,w,U-X,V-Y,a))
    for (l,x,y),ts in joint.items():
        rows=[t[0]for t in ts];change=len(set(t[1]for t in ts))>1
        if len(ts)==2 and all(t[-1] is None for t in ts):
            a,b=[math.atan2(t[3],t[2])for t in ts]
            angle=round(abs(180-abs(math.degrees(a-b))),3)
            label='转45' if abs(angle-45)<.1 else '转90' if abs(angle-90)<.1 else '直续' if angle<.1 else '其他转角'
        else:
            angle=None;label='分支候选' if len(ts)>2 else '接弧' if len(ts)==2 else '单端'
        if change:count['变宽节点']+=1
        count[label]+=1
        if len(ts)>1:net['nodes'].append([l,x,y,label,angle,rows,change])
    for a in net['vias']:
        layers=sorted({l for l in net['used']if (l,a[2],a[3])in joint})
        a.append(layers)
        if len(layers)>1:count['多层触孔']+=1
    index=defaultdict(list)
    for (l,x,y),ts in joint.items():index[l].append((x,y,[a[0]for a in ts]))
    for arr in index.values():arr.sort()
    for p in net['pads']:
        hit=joint.get((p[3],*p[4]),[]) if p[3]in net['used']else []
        p.append([a[0]for a in hit])
        more=touches(p,board['objects'][p[0]],lib[p[6]],index) if not hit else None
        p.append(more)
        if hit:count['同面脚心']+=1
        elif more:count['同面偏心']+=1
    net['length']=round(total,5);net['counts']=count;stats.update(count)
def examine(q,rr,board,lib):
    require(all(q.get(k)==board.get(k)for k in ('code','uuid','board','sha256')),'板组')
    require(Counter(t for t,i in rr)==Counter(q['active']),'有效记录')
    s=Counter(boards=1);nets=defaultdict(newnet);pour={};other=[];stack=[]
    for (t,i),(k,h,v)in rr.items():
        if not isinstance(v,dict):continue
        l=v.get('layerId');name=v.get('netName') or ''
        if t in ('LINE','ARC')and copper(l):
            a=[k,i,l,v.get('width'),v['startX'],v['startY'],v['endX'],v['endY'],(v.get('angle') or 0) if t=='ARC' else None]
            nets[name]['tracks'].append(a);s[t]+=1
        elif t=='VIA':
            nets[name]['vias'].append([k,i,v['centerX'],v['centerY'],v.get('holeDiameter'),v.get('viaDiameter'),v.get('viaType'),v.get('unusedInnerLayers')])
            s[t]+=1
        elif t in ('POUR','FILL','POLY','TEARDROP','LAYER_FILL') and (copper(l) or t=='LAYER_FILL'):
            a=[k,t,i,l,[]];nets[name]['areas'].append(a);s[t]+=1
            if t=='POUR':pour[i]=a
        elif t=='PAD':
            nets[name]['extra'].append([k,i,l,v.get('centerX'),v.get('centerY'),v.get('num')]);s[t]+=1
        elif t=='LAYER' and v.get('use'):
            z=unpack(i);l=l or (z[1]if len(z)>1 else None)
            if copper(l):stack.append([l,v.get('layerType'),k])
    for (t,i),(k,h,v)in rr.items():
        if t=='POURED':
            z=unpack(i);ref=z[1]if len(z)>1 else None
            r=[k,i,len(v.get('pourFill')or [])]
            if ref in pour:pour[ref][4].append(r);s['关联铺铜结果']+=1
            else:other.append(r)
            s[t]+=1
    for i,c in board['objects'].items():
        require(rr['COMPONENT',i][0]==c['line'],'实例')
        for p in c['pads']:
            origin=lib[p['lib']]
            require(xy3(convert(c)(*origin[3:5]))==p['at'],'焊盘坐标')
            face=origin[2]
            if c['layerId']==2 and face in (1,2):face=3-face
            nets[p['net']]['pads'].append([i,c['ref'],p['pin'],face,p['at'],p['row'],p['lib'],p['state']]);s['定位脚']+=1
    for name,a in nets.items():
        a['used']=sorted({x[2]for x in a['tracks']});inspectnet(a,s,board,lib)
        if name:
            s['有名网']+=1
            if a['tracks']:s['有线网']+=1
            if a['pads']and not a['tracks']:s['有脚未见线']+=1
    s['有线板']=int(s['LINE']+s['ARC']>0)
    return dict(**sub(board,'code board uuid boardTitle sha256'),nets=nets,orphan=other,layers=stack,stats=s)
def scan(n):
    src=load(n);old=read(data(n));require(src['sourceSHA']==old['sourceSHA'] and src['uid']==old['uid'],'版本')
    libs={};jobs=[];s=Counter(records=src['records'])
    for q,r in docs(src):
        if q['type']=='FOOTPRINT':
            libs.update({k:pads(k,v)for (t,i),(k,h,v)in r.items() if t=='PAD'})
        else:jobs.append((q,r));s['pcbRows']+=q['last']-q['first']+1
    require(len(jobs)==len(old['boards']),'板数')
    bs=[]
    for (q,r),b in zip(jobs,old['boards']):
        v=examine(q,r,b,libs);bs.append(v);s.update(v['stats'])
    write(file5(n),dict(**sub(src,'uid name no group sourceSHA'),boards=bs,stats=s))
    return dict(no=n,state='READ',sourceSHA=src['sourceSHA'],stats=s)
if __name__=='__main__':
    cat=read(OUT/'目录.json');ids=[v['no']for v in cat if v['state']!='MISSING']
    if sys.argv[1:]:ids=list(map(int,sys.argv[1:]))
    with concurrent.futures.ProcessPoolExecutor(3)as pool:results=list(pool.map(run3,itertools.repeat(scan),ids))
    require(all(t['state']=='READ'for t in results),[t['no']for t in results if t['state']!='READ'])
    if not sys.argv[1:]:write(L5/'重读清单.json',results+[sub(v,'no uid state')for v in cat if v['state']=='MISSING'])
    print(sum((Counter(x['stats'])for x in results),Counter()))
