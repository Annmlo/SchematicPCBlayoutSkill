"""Measure anchor relationships only. No estimated font bounds."""
from visual_scan import *
def mfile(n):return L6/'排版量测'/f'{n:03}.json'
def caption(a):
    if a['type']=='TEXT':return str(a.get('value') or '')
    if a['type']=='STRING':return str(a.get('text') or '')
    return ' '.join(str(a.get(k) or '')for k in ('key','value') if a.get(k+'Visible'))
def angle6(a):
    deg=a.get('angle',a.get('rotation'))
    return rnd(deg%360) if num(deg) else None
def style(a):
    return [a.get(k) for k in ('fontSize','fontFamily','strokeWidth','bold','fontWeight','italic','origin','align','mirror','reverse','color','fillColor','expansion','underline','strikeout')]+[angle6(a)]
def alignments(labels):
    groups=defaultdict(list);styles=Counter();copies=defaultdict(list)
    for a in labels:
        t=(a['role'],a['layer'],json.dumps(style(a),ensure_ascii=False))
        styles[t]+=1
        if a.get('offset') and a['role']=='位号':copies[t+tuple(a['offset'])].append(a['line'])
        for z in 'xy':groups[t+(z,rnd(a[z]))].append(a)
    out=[]
    for (role,layer,sty,z,c),g in groups.items():
        axis='y' if z=='x' else 'x'
        g.sort(key=lambda a:a[axis])
        if len({rnd(a[axis]) for a in g})<3:continue
        gaps=[rnd(b[axis]-a[axis]) for a,b in zip(g,g[1:])]
        out.append(dict(axis=z,c=c,layer=layer,role=role,rows=[a['line'] for a in g],gaps=gaps))
    return dict(align=sorted(out,key=lambda g:-len(g['rows'])),styles=[[r,l,json.loads(s),count]for (r,l,s),count in styles.most_common()],repeat=[v for v in copies.values() if len(v)>=3])
def nearby(labels,features):
    if not labels or not features:return {}
    # Resolve ties by source row, preserving zero-distance points.
    ref,geo=zip(*features);tree=sh.STRtree(geo)
    ix,ds=tree.query_nearest(sh.points([(a['x'],a['y'])for a in labels]),return_distance=True)
    pairs={}
    for (i,j),d in zip(ix.T,ds):
        k=labels[i]['line'];v=[rnd(d),ref[j]]
        if k not in pairs or v<pairs[k]:pairs[k]=v
    return pairs
def measure6(d,b,outline):
    lab=[a for a in d['labels'] if a['placed'] and a['show'] and caption(a).strip()]
    m=alignments(lab);m.update(code=d['code'],uuid=d['uuid'],sha256=d['sha256'],count=len(lab))
    near={};drawing={};miss=[]
    for layer in ([3,4] if b else [0]):
        group=[a for a in lab if a['layer']==layer]
        features=defaultdict(list);lines=[];pads6=[];rings=[]
        if b:
            for r in outline.get('rings',[]):
                if len(r)>=2:
                    features['边'].append([len(rings),LineString(r)]);rings.append(r)
            for net in b['nets'].values():
                for p in net['pads']:
                    if p[3] in (12,layer-2) and p[4]:
                        pads6.append(p[4]);features['脚心'].append([p[5] or p[6],Point(p[4])])
                for row,i,l,w,x,y,u,v,ang in net['tracks']:
                    if l!=layer-2:continue
                    pts=[(x,y),(u,v)]
                    if ang is not None:
                        try:pts=pts[:1]+arc(*pts,ang)
                        except (ValueError,ArithmeticError):miss.append(row);continue
                    lines.append([w,[xy3(p)for p in pts]])
                    features['线'].append([row,LineString(pts) if pts[0]!=pts[-1] else Point(pts[0])])
        else:
            for row,i,x,y,u,v in d['segments']:
                pts=[(x,y),(u,v)];lines.append([1,pts])
                features['线'].append([row,LineString(pts) if pts[0]!=pts[-1] else Point(pts[0])])
        boxes=[]
        for p in d['objects'].values():
            if b and p.get('layerId')!=layer-2:continue
            rect6=p.get('span')or p.get('body')or p.get('box')
            if rect6:
                boxes.append(rect6);features['框'].append([p['line'],box(*rect6)])
        if not b:
            for rec in d['rects']:
                if rec['box'] and not rec['angle']:features['分区线'].append([rec['line'],box(*rec['box']).boundary])
        for name,ft in features.items():
            for k,pair in nearby(group,ft).items():near.setdefault(str(k),{})[name]=pair
        drawing[layer]=dict(lines=lines,pads=pads6,rings=rings,boxes=boxes,rects=[r['box'] for r in d.get('rects',[]) if r['box']and not r['angle']])
    m.update(near=near,skipped=miss)
    return m,drawing
def process(n):
    v=read(f6(n));route=read(file5(n));area6=read(plan(n))
    require(all(old['sourceSHA']==v['sourceSHA'] and old['uid']==v['uid'] for old in [route,area6]),'版本')
    boards={b['uuid']:b for b in route['boards']};plans={b['uuid']:b for b in area6['boards']}
    mm=[];views=[]
    for d in v['docs']:
        b=o=None
        if d['code'].startswith('B'):
            b=boards.pop(d['uuid']);o=plans.pop(d['uuid'])
            require(all(d.get(k)==b.get(k)==o.get(k) for k in ('board','sha256','code')),'板组')
        m,view=measure6(d,b,o and o['outline']);mm.append(m)
        labels=[dict(**sub(a,'line layer role x y offset ref fontSize strokeWidth mirror reverse origin align'),deg=angle6(a),text=caption(a)[:120]) for a in d['labels'] if a['placed']and a['show']and caption(a).strip()]
        views.append(dict(**sub(d,'code title board stats'),layers=view,labels=labels,**sub(m,'align near')))
    require(not boards and not plans,'缺板')
    write(mfile(n),dict(**sub(v,'no uid sourceSHA'),docs=mm))
    write(L6/'图册数据'/f'{n:03}.json',dict(**sub(v,'no name group'),docs=views))
    return dict(no=n,state='READ')
if __name__=='__main__':
    for directory in (mfile(0).parent,L6/'图册数据'):directory.mkdir(parents=True,exist_ok=True)
    ids=list(map(int,sys.argv[1:]))or [a['no']for a in read(L6/'重读清单.json') if a['state']=='READ']
    with concurrent.futures.ProcessPoolExecutor(3) as pool:results=list(pool.map(run3,itertools.repeat(process),ids))
    require(all(t['state']=='READ'for t in results),[t['no']for t in results if t['state']!='READ'])
    print(len(ids))
