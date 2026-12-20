"""Layer 6. Read native text settings. All positions in document coordinates."""
from route_scan import *
L6=OUT/'第六层_视觉审美'
def f6(n):return L6/'图文证据'/f'{n:03}.json'
def gather(q,rr,src,pcb):
    require(all(q.get(k)==src.get(k) for k in ('uuid','code','board','sha256')),q['code'])
    labels=[];stats=Counter();decor=[];layers={}
    objs=list(src['objects'].values()) if pcb else src['components']+src['flags']
    objects={a['id']:sub(a,'id ref line x y angle layerId kind body span box foot sources match') for a in objs}
    for (t,i),(k,h,v) in rr.items():
        if pcb and t=='LAYER':layers[str(i)]=sub(v,'layerType layerName show use')
        if pcb and v and isinstance(v,dict) and v.get('layerId') in (3,4) and t not in ('ATTR','STRING'):
            decor.append([k,t,i]);stats['板级丝印其他图元']+=1
        if t not in (('ATTR','STRING')if pcb else ('ATTR','TEXT')):continue
        free=t!='ATTR';key=v.get('key');layer=v.get('layerId') if pcb else 0
        if pcb and layer not in (3,4):
            stats['非丝印文字']+=1;continue
        show=free or bool(v.get('keyVisible') or v.get('valueVisible'))
        role=('独立文字' if free else '位号' if key=='Designator' else '属性')
        a=dict(line=k,id=i,type=t,role=role,layer=layer,show=show,**sub(v,'key value text keyVisible valueVisible parentId x y fontSize fontFamily fontWeight bold italic strokeWidth origin align angle rotation mirror reverse expansion color fillColor locked strikeout underline'))
        a['placed']=all(num(a.get(z))for z in ('x','y'))
        p=objects.get(a.get('parentId'))
        if p and a['placed'] and num(p.get('x')) and num(p.get('y')):
            a['offset']=[rnd(a[z]-p[z])for z in ('x','y')]
            a['ref']=p.get('ref')
        labels.append(a)
        prefix='板' if pcb else '图'
        stats[prefix+('开启' if show else '关闭')+role]+=1
        if show and not a['placed']:stats[prefix+'开显缺坐标']+=1
    d=dict(**sub(q,'code uuid board boardTitle title sha256 first last'),objects=objects,labels=labels,stats=stats)
    if pcb:d.update(layers=layers,decor=decor,outline=src['outline'])
    else:d.update(rects=src['rects'],segments=src['segments'])
    return d
def scan6(n):
    x=load(n);pg=read(scene(n));br=read(data(n));result=[];stats=Counter(records=x['records'])
    for old,stream,typ,key6 in [(pg,documents,'SCH_PAGE','pages'),(br,docs,'PCB','boards')]:
        require(old['uid']==x['uid'] and old['sourceSHA']==x['sourceSHA'],'版本')
        jobs={p['uuid']:p for p in old[key6]}
        for q,r in stream(x):
            if q['type']!=typ:continue
            d=gather(q,r,jobs.pop(q['uuid']),typ=='PCB')
            result.append(d);stats.update(d['stats']);stats[key6]+=1
        require(not jobs and stats[key6]==len(old[key6]),'缺文档')
    write(f6(n),dict(**sub(x,'uid no name group sourceSHA'),docs=result,stats=stats))
    return dict(no=n,state='READ',sourceSHA=x['sourceSHA'],stats=stats)
if __name__=='__main__':
    f6(0).parent.mkdir(parents=True,exist_ok=True)
    cat=read(OUT/'目录.json');ids=[v['no']for v in cat if v['state']!='MISSING']
    if sys.argv[1:]:ids=list(map(int,sys.argv[1:]))
    with concurrent.futures.ProcessPoolExecutor(3)as pool:results=list(pool.map(run3,itertools.repeat(scan6),ids))
    require(all(t['state']=='READ'for t in results),[t['no']for t in results if t['state']!='READ'])
    if not sys.argv[1:]:write(L6/'重读清单.json',results+[sub(v,'no uid state')for v in cat if v['state']=='MISSING'])
    print(sum((Counter(x['stats'])for x in results),Counter()))
