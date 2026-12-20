"""Layer 2 schematic measurements. All coordinates are native and all rules are descriptive."""
from compose_scan import *
import itertools,bisect
def delta(a,b):return round(a-b,5)
def merge(bs):return extent(pt for b in bs for pt in corners(b))
def overlap(a,b):
    return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1])) if a and b else 0
def margins(a,b):
    return [delta(b[0],a[0]),delta(b[1],a[1]),delta(a[2],b[2]),delta(a[3],b[3])] if a and b else None
def gap(a,b):
    if not a or not b:return None
    for i in (0,1):
        j=1-i
        if max(a[i],b[i])>=min(a[i+2],b[i+2]):continue
        if a[j+2]<=b[j]:return ['XY'[j],delta(b[j],a[j+2])]
        if b[j+2]<=a[j]:return ['XY'[j],delta(a[j],b[j+2])]
def positioned(a):return num(a.get('x')) and num(a.get('y'))
def classify_boxes(p,paper):
    inner=paper.get('inner');title=paper.get('title')
    boxes=[];owner={};byid={c['id']:c for c in p['components']}
    for r in sorted(p['rects'],key=lambda x:area(x['box'])):
        b=r['box'];kind='OTHER';ids=[];notes=[];used=None
        if b and area(b)>0 and not r['angle']:
            matches=[c for c in p['components'] if inside(b,c['x'],c['y'])]
            notes=[t['line'] for t in p['text'] if inside(b,t['x'],t['y'])]
            if inner and overlap(inner,b)==0:kind='OFF'
            elif matches:
                ids=[c['id'] for c in matches if c['id'] not in owner]
                kind='ZONE' if ids else 'WRAP'
                for i in ids:owner[i]=r['line']
                used=merge([byid[i]['geometry'] for i in ids])
            else:kind='NOTE' if notes else 'EMPTY'
        boxes.append(dict(line=r['line'],box=b,kind=kind,ids=ids,notes=notes,used=used,inset=margins(b,used),titleOverlap=bool(overlap(b,title))))
    zones=[r for r in boxes if r['kind']=='ZONE']
    lanes=[]
    for a,b in itertools.combinations(zones,2):
        pair=gap(a['box'],b['box'])
        if pair:
            # Only report clear sightlines between facing edges.
            u='XY'.index(pair[0]);v=1-u
            i,j=sorted((a['box'],b['box']),key=lambda r:r[u])
            span=[0]*4;span[u]=i[u+2];span[u+2]=j[u];span[v]=max(i[v],j[v]);span[v+2]=min(i[v+2],j[v+2])
            if any(overlap(t['box'],span)>0 for t in zones):continue
            lanes.append([a['line'],b['line'],*pair])
    return boxes,owner,lanes
def axes(parts):
    families=[];runs=[]
    for axis in (0,1):
        inc='xy'[axis];stable='yx'[axis];buckets=defaultdict(list)
        for c in parts:
            if not positioned(c):continue
            prefix=re.sub(r'\d+[a-zA-Z]?$','',c['ref'])
            buckets[prefix,round(c[stable],4)].append(c)
        for (prefix,base),line in buckets.items():
            if len(line)<3:continue
            line.sort(key=lambda c:c[inc])
            ds=[delta(b[inc],a[inc]) for a,b in zip(line,line[1:])]
            if len({c[inc] for c in line})<3:continue
            families.append(dict(axis=inc.upper(),fixed=base,prefix=prefix,ids=[c['id'] for c in line],steps=ds))
            start=0
            for j in range(1,len(ds)+1):
                if j!=len(ds) and abs(ds[j]-ds[start])<=.0001:continue
                if j-start>=2 and ds[start]>.0001:
                    group=line[start:j+1]
                    sizes=[delta(c['body'][axis+2],c['body'][axis]) for c in group if area(c['body'])>0]
                    ratio=round(ds[start]/statistics.median(sizes),4) if len(sizes)==len(group) and min(sizes)>0 else None
                    runs.append(dict(axis=inc.upper(),fixed=base,start=group[0][inc],pitch=ds[start],ids=[c['id'] for c in group],ratio=ratio))
                start=j
    return sorted(families,key=lambda f:-len(f['ids'])),sorted(runs,key=lambda f:-len(f['ids']))
def buses(run,byid,wsegs,boards):
    items=[byid[i] for i in run['ids']]
    if any(len(c['pins'])!=2 or len(set(p[0] for p in c['pins']))!=2 or any(not p[0] for p in c['pins']) for c in items):return None
    nums=sorted(p[0] for p in items[0]['pins'])
    if any(sorted(p[0] for p in c['pins'])!=nums for c in items):return None
    side=[];axis='XY'.index(run['axis'])
    for no in nums:
        pins=[next(p for p in c['pins'] if p[0]==no) for c in items]
        fixed={p[4-axis] for p in pins};ordered=[p[3+axis] for p in pins]
        straight=len(fixed)==1 and len(set(ordered))==len(pins) and sorted(ordered)==ordered
        names=sorted(set(t for p in pins for t in p[6]))
        wire=next(iter(pins[0][5]),None)
        shared=bool(wire and all(p[5]==[wire] for p in pins))
        lines=[];joined=False
        if straight and shared:
            a=next(iter(fixed));l,r=ordered[0],ordered[-1]
            intervals=[]
            for k,g,x,y,u,v in wsegs[wire]:
                m,t,n,z=(x,y,u,v) if not axis else (y,x,v,u)
                if t!=a or z!=a or m==n:continue
                start,end=sorted([m,n])
                if end>l and start<r:intervals.append((start,end,k))
            cursor=l
            for start,end,k in sorted(intervals):
                if start>cursor+.00001:break
                lines.append(k);cursor=max(end,cursor)
            joined=cursor>=r and bool(lines)
        side.append(dict(pin=no,names=names,fixed=next(iter(fixed)) if len(fixed)==1 else None,wire=wire if shared else None,straight=straight,continuous=joined,lines=lines))
    # Board identities are kept separate. Do not infer electrical equivalence by position.
    evidence={}
    for code,padmap in boards.items():
        rows=[padmap.get((c['id'],no),[]) for c in items for no in nums]
        if not any(rows):continue
        ok=all(len(x)==1 and x[0][1] in ('BOTH','GROUP') and x[0][0] for x in rows)
        distinct=[sorted({u[0] for pins in rows[i::2] for u in pins}) for i in (0,1)]
        evidence[code]=dict(complete=ok,nets=distinct)
    single=all(len(s['names'])==1 for s in side)
    conflict=any(len(s['names'])>1 for s in side) or any(any(len(t)>1 for t in b['nets']) for b in evidence.values())
    clear=single and side[0]['names']!=side[1]['names'] and all(s['continuous'] for s in side)
    exact=clear and any(x['complete'] and x['nets']==[s['names'] for s in side] for x in evidence.values())
    if conflict:status='SPLIT'
    elif exact and all(x['complete'] and x['nets']==[s['names'] for s in side] for x in evidence.values()):status='PAIRED'
    elif clear:status='SHEET'
    else:status='OPEN'
    return dict(state=status,sides=side,boards=evidence)
def baselines(items,field):
    d=defaultdict(list)
    for c in items:
        if positioned(c):d[round(c[field],4)].append(c['line'])
    return [[x,lines] for x,lines in sorted(d.items(),key=lambda t:-len(t[1])) if len(lines)>=2]
def linesummary(p):
    wsegs=defaultdict(list);stats=Counter();hs=[];vs=[];starts=defaultdict(set);allp=[]
    for s in p['segments']:
        k,g,x,y,u,v=s
        wsegs[g].append(s);allp.extend([(x,y),(u,v)])
        if (x,y)==(u,v):stats['point']+=1;continue
        typ='H' if y==v else 'V' if x==u else 'D'
        if typ=='H':hs.append([min(x,u),max(x,u),y,k,g])
        if typ=='V':vs.append([x,min(y,v),max(y,v),k,g])
        for a in ((x,y),(u,v)):starts[g,a].add(typ)
        stats[typ]+=1
    elbows=[[g,*pt] for (g,pt),dirs in starts.items() if 'H' in dirs and 'V' in dirs]
    crosses=[];vs.sort();xx=[v[0] for v in vs]
    for lo,hi,y,k,g in hs:
        for x,b,t,j,f in vs[bisect.bisect_right(xx,lo):bisect.bisect_left(xx,hi)]:
            if b<y<t and g!=f:crosses.append([k,j,x,y])
    return wsegs,dict(counts=stats,bends=elbows,crosses=crosses,extent=extent(allp))
def marked(p,owner,wsegs):
    named=defaultdict(lambda:dict(groups=[],pins=[],zones=set(),labels=[],stubs=[]));local=defaultdict(list)
    for c in p['components']:
        for num_,nm,lib,x,y,ids,names in c['pins']:
            for i in ids:local[i].append([c['id'],num_,x,y])
    for gid,w in p['wires'].items():
        if len(w['names'])!=1:continue
        key=w['names'][0];e=named[key];e['groups'].append(gid)
        e['pins'].extend(local[gid]);e['zones'].update(owner[u[0]] for u in local[gid] if u[0] in owner)
        labels=[a for a in w['attrs'] if a['key']=='NET' and a['showValue'] and positioned(a)]
        for a in labels:e['labels'].append([gid,a['line'],a['x'],a['y'],a['rotation']])
        seg=[s for s in wsegs[gid] if s[2:4]!=s[4:]]
        if len(seg)==1 and labels:
            k,_,x,y,u,v=seg[0]
            if x==u or y==v:e['stubs'].append([gid,k,'H' if y==v else 'V',round(abs(x-u)+abs(y-v),5)])
    for key,e in named.items():
        e['zones']=sorted(e['zones']);e['type']=netclass(key)
    return named
def layouts(p):
    paper=p['sheets'][0] if len(p['sheets'])==1 else {}
    inner,title=paper.get('inner'),paper.get('title')
    parts=p['components'];byid={c['id']:c for c in parts}
    boxes,owner,lanes=classify_boxes(p,paper)
    wsegs,lines=linesummary(p);nets=marked(p,owner,wsegs)
    axes_,runs=axes(parts);boardmaps={}
    for code,rows in p['boardEvidence'].items():
        t=defaultdict(list)
        for i,n,v,s,k in rows:t[i,n].append([v,s,k])
        boardmaps[code]=t
    for run in runs:
        run['bus']=buses(run,byid,wsegs,boardmaps)
        run['zones']=sorted({owner[i] for i in run['ids'] if i in owner})
    ground=[a for a in p['flags'] if a['kind']=='参考地候选' and positioned(a)]
    gbase=[dict(x=a['x'],y=a['box'][3],line=a['line']) for a in ground if a['box']]
    geo=merge([v['geometry'] for v in parts])
    outside=[c['id'] for c in parts if inner and c['geometry'] and not contains(inner,c['geometry'])]
    overt=[c['id'] for c in parts if overlap(title,c['geometry'])>0]
    visible=Counter();offsets=Counter()
    for c in parts:
        for a in c['attrs']:
            if a['showValue'] and positioned(a):
                visible[a['key']]+=1
                offsets[(a['key'],delta(a['x'],c['x']),delta(a['y'],c['y']),a['rotation'])]+=1
    txt=[v for v in p['text'] if positioned(v) and v['text'].strip()]
    local=[v for v in txt if not inner or inside(inner,v['x'],v['y'])]
    off=[v['line'] for v in txt if inner and not inside(inner,v['x'],v['y'])]
    outsideNotes=[b['line'] for b in boxes if b['kind']=='OFF']
    count=len(parts);used=round(len(owner)/count,4) if count else None
    styles=Counter(t['fontSize'] for t in local if num(t['fontSize']))
    zoneCount=sum(b['kind']=='ZONE' for b in boxes)
    typ='无位号' if not parts else '多区' if zoneCount>=2 else '单区' if zoneCount else '无框分组'
    shadow=[(s[0],s[1]) for s in offsets.most_common() if s[1]>=2]
    return dict(code=p['code'],uuid=p['uuid'],title=p['title'],schematic=p['schematic'],board=p['board'],boardTitle=p['boardTitle'],
            count=count,form=typ,mode=paper.get('mode','UNKNOWN'),inner=inner,titleBlock=title,extent=geo,
            margins=margins(inner,geo),outside=outside,titleHits=overt,boxes=boxes,lanes=lanes,coverage=used,
            ungrouped=[i for i in byid if i not in owner],zones=zoneCount,offBoxes=outsideNotes,
            rowAxes=axes_,runs=runs,lines=lines,nets=nets,visible=visible,offsets=[[ *k,v] for k,v in shadow],
            noteFonts=styles.most_common(),textRows=baselines(local,'y'),textColumns=baselines(local,'x'),offText=off,
            groundCount=len(ground),groundAngles=Counter(str(a['angle']) for a in ground),groundAnchor=baselines(ground,'y'),groundBottom=baselines(gbase,'y'))
def measure(n):
    d=read(scene(n));raw=read(path(n));require(d['sourceSHA']==raw['sourceSHA'] and d['uid']==raw['uid'],'版本')
    pages=[layouts(p) for p in d['pages']];stats=Counter();scope=defaultdict(lambda:defaultdict(list))
    for q in pages:
        if q['schematic']:
            for name,v in q['nets'].items():
                if v['labels']:scope[q['schematic']][name].append(q['code'])
    for q in pages:
        cross={k:[v for v in scope[q['schematic']][k] if v!=q['code']] for k,row in q['nets'].items()
               if row['labels'] and q['schematic'] and len(scope[q['schematic']][k])>1}
        q['otherPages']=cross
        k=q['lines']['counts'];stats.update(pages=1,components=q['count'],zones=q['zones'],placed=q['count']-len(q['ungrouped']),paper=int(bool(q['inner'])),title=int(bool(q['titleBlock'])),axes=len(q['rowAxes']),runs=len(q['runs']),ground=q['groundCount'],bends=len(q['lines']['bends']),crossings=len(q['lines']['crosses']),offBoxes=len(q['offBoxes']),offText=len(q['offText']),labeled=sum(len(a['labels']) for a in q['nets'].values()),stubs=sum(len(a['stubs']) for a in q['nets'].values()),withPeers=int(bool(cross)),segmentRows=sum(k.values()))
        stats.update(k)
        stats.update(r['bus']['state'] for r in q['runs'] if r['bus'])
        stats.update({q['form']:1})
        if q['count']:
            stats.update(usedPages=1,withGround=int(q['groundCount']>0),withGroundBase=int(bool(q['groundBottom'])),withRuns=int(bool(q['runs'])),withZones=int(q['zones']>0),withBaselines=int(bool(q['textRows'])),withOffsets=int(bool(q['offsets'])),withAxes=int(bool(q['rowAxes'])),withNames=int(bool(q['nets'])))
    data={k:d[k] for k in ('name','group','no','uid','sourceSHA')}
    data.update(pages=pages,stats=stats)
    write(report(n),data)
    return dict(no=n,state='MEASURED',sourceSHA=d['sourceSHA'],stats=stats)
def calc(n):
    try:return measure(n)
    except Exception:
        traceback.print_exc();return dict(no=n,state='ERROR')
if __name__=='__main__':all_items(calc,'量测清单.json')
