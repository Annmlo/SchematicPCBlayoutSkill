"""Re-read native placements and pads. No EDA edits or routing."""
from space_measure import *
L4=OUT/'第四层_器件摆放决策'
def data(n):return L4/'逐件证据'/f'{n:03}.json'
def dist(a,b):return round(math.dist(a,b),4)
def role(o):
    if o.get('locked'):return '锁定'
    if o['kind'] in ('开关按键','连接器','机械/标识','发光器件','测试点'):return '机械与可达'
    if o['kind'] in ('控制器','通信','开关电源','稳压','模拟','电源管理','存储','驱动','传感') or re.fullmatch(r'U\d+[A-Z]?',o['ref'] or ''):return '主件候选'
    if o['kind']=='晶振':return '时钟候选'
    if o['kind'] in ('电容','电阻','电感','磁珠','二极管','保护'):return '支路候选'
    return '另查'
def measure(b,rr,libs,v):
    rows={};byNet=defaultdict(lambda:defaultdict(list));stats=Counter(boards=1)
    physical={a['id']:a for a in v['objects']}
    require(len(b['objects'])==v['stats']['top']+v['stats']['bottom']+sum(not a['ref']for a in b['objects']),'数量')
    for o in b['objects']:
        i=o['id'];k,h,u=rr['COMPONENT',i];c=physical[i]
        require(k==o['line']==c['line'] and all(u.get(t)==o.get(t)==c.get(t)for t in ['layerId','angle','locked','x','y']),'坐标')
        lib=libs.get(o['foot'],{});pp=lib.get('pads',[])
        a=dict(**sub(c,'id ref line model x y layerId angle locked kind sources match span inside edgeDist footName projectedOut'),role=role(o),foot=o['foot'],pads=[],unresolved=[],comparisons=[])
        rows[i]=a;stats['instances']+=1;stats['libraryPads']+=len(pp);stats[a['role']]+=1
        if o['ref']:stats['refs']+=1
        tr=convert(o);w=Counter(x[0]for x in o['confirmed'])
        for num_,net,line,state,page,obj in o['confirmed']:
            candidates=[p for p in pp if str(p[1])==num_ and num(p[3])and num(p[4])]
            if len(candidates)!=1 or w[num_]!=1 or not num_ or o['layerId']not in (1,2):
                a['unresolved'].append([num_,net,line,len(candidates)]);stats['ambiguous']+=1;continue
            p=candidates[0];point=xy3(tr(p[3],p[4]))
            pin=dict(pin=num_,net=net,at=point,lib=p[0],row=line,state=state,page=page,obj=obj,through=bool(p[7]),offset=p[9:11],special=p[12])
            a['pads'].append(pin);byNet[net][i].append(pin);stats['located']+=1
        if a['pads']:stats['withPads']+=1
    # Hold the peer's actual pad numbers fixed across both orientations.
    for i,a in rows.items():
        if a['role']!='支路候选' or len(a['pads'])!=2 or len(libs[a['foot']]['pads'])!=2:continue
        p,q=a['pads'];m,l=p['net'],q['net']
        if m==l:continue
        maps=[byNet[m],byNet[l]]
        pivot=[a['x'],a['y']]
        cand=set.union(*(set(h)for h in maps))-{i}
        peers=[j for j in cand if rows[j]['role']=='主件候选' or (rows[j]['role']=='锁定' and re.fullmatch(r'U\d+',rows[j]['ref'] or ''))]
        def closest(p,pool):
            return min(pool,key=lambda v:(dist(p['at'],v['at']),v['row']))
        def score(j):
            pairs=[]
            for pin,h in zip((p,q),maps):
                if j not in h:continue
                r=closest(pin,h[j]);t=pin['at'];dest=r['at']
                alt=[2*x-y for x,y in zip(pivot,t)]
                pairs.append([pin['pin'],pin['net'],r['pin'],dist(t,dest),dist(alt,dest),r['row']])
            return dict(peer=j,pairs=pairs,faces=[a['layerId'],rows[j]['layerId']],anchor=dist(pivot,[rows[j]['x'],rows[j]['y']]))
        double=[j for j in peers if all(j in h for h in maps)]
        # Keep a same-IC pair as an observation. The shorter pose does not assign a functional owner.
        if double:
            goals=[score(j)for j in double]
            goals.sort(key=lambda x:(sum(p[3]for p in x['pairs']),x['peer']))
            a['comparisons']=goals[:3];a['peerCount']=len(goals)
            stats['twoSides']+=1
            if len(goals)==1:stats['onePeer']+=1
        else:
            for pin,h in zip((p,q),maps):
                if netclass(pin['net']) in ('参考地候选','电源候选'):continue
                other=[j for j in peers if j in h]
                if other:
                    a['comparisons'].append(min((score(j)for j in sorted(other)),key=lambda x:x['pairs'][0][3]))
            if a['comparisons']:stats['singleOnly']+=1
    return dict(**sub(b,'code board boardTitle uuid sha256'),outline=v['outline']['mode'],panel=v['panel'],objects=rows,stats=stats)
def scan4(n):
    src=load(n);prior=read(raw(n));layout=read(plan(n))
    require(all(t['sourceSHA']==src['sourceSHA']and t['uid']==src['uid']for t in (prior,layout)),'版本')
    libs={};todo=[];stats=Counter(records=src['records'])
    for q,r in docs(src):
        if q['type']=='FOOTPRINT':
            libs[q['uuid']]=fp(q,r);stats['footprints']+=1
        else:todo.append((q,r))
    require(all(libs[i]==v for i,v in prior['libs'].items()),'封装差异')
    require(len(todo)==len(prior['boards'])==len(layout['boards']),'板数')
    boards=[]
    for (q,r),b,v in zip(todo,prior['boards'],layout['boards']):
        require(all(q[t]==b[t]==v[t]for t in ['uuid','board','sha256','code']),'板身份')
        require(Counter(t for t,i in r)==Counter(q['active']),'记录')
        a=measure(b,r,libs,v);boards.append(a);stats.update(a['stats'])
    write(data(n),dict(**sub(src,'uid no group sourceSHA name'),boards=boards,stats=stats))
    return dict(no=n,state='READ',sourceSHA=src['sourceSHA'],stats=stats)
if __name__=='__main__':
    cat=read(OUT/'目录.json');ids=[x['no']for x in cat if x['state']!='MISSING']
    if sys.argv[1:]:ids=list(map(int,sys.argv[1:]))
    with concurrent.futures.ProcessPoolExecutor(3)as pool:
        results=list(pool.map(run3,itertools.repeat(scan4),ids))
    require(all(t['state']=='READ'for t in results),[t['no']for t in results if t['state']!='READ'])
    if not sys.argv[1:]:write(L4/'重读清单.json',results+[sub(v,'no uid state')for v in cat if v['state']=='MISSING'])
    print(sum((Counter(x['stats'])for x in results),Counter()))
