"""Read-only board space queries. Rehearsals use an independent, explicitly dimensioned model."""
from space_scan import *
import argparse
def project(n):
    d=load(n);v=read(plan(n))
    require(v['sourceSHA']==d['sourceSHA'] and v['uid']==d['uid'],'源包摘要或工程不符')
    require([(a['uuid'],a['sha256'],a['board'])for a in d['docs']if a['type']=='PCB']==[(a['uuid'],a['sha256'],a['board'])for a in v['boards']],'PCB 版本不符')
    for b in v['boards']:
        b['sheets']=[sub(x,'code uuid title') for x in d['docs'] if x['type']=='SCH_PAGE' and b['board'] and x.get('board')==b['board']]
    return v
def get(n,c):
    b=next((b for b in project(n)['boards'] if b['code']==c.upper()),None)
    require(b,'板号不存在，先查 show');return b
def parts(b,ids):
    keys=set(ids);return [v for v in b['objects']if v['id'] in keys]
def one(b,key):
    c=[v for v in b['objects']if v['id']==key or v['ref'] and v['ref'].casefold()==key.casefold()]
    require(len(c)==1,'缺失或多义，先查 board 后用 ID')
    return c[0]
def findnet(b,name):
    a=next((v for v in b['nets']if v['net']==name),None)
    require(a,'无双侧证据支持的多实例关系，回查第一层')
    return dict(a,objects=parts(b,a['ids']))
def zone(b,pg,line):
    v=next((v for v in b['blocks']if v['page']==pg.upper() and v['line']==line),None)
    require(v,'没有已配对的归框脚，回查板组、页、原行及第一层')
    return dict(v,objects=parts(b,v['ids']))
def detail(n,b,key):
    v=one(b,key);d=read(raw(n))
    require(d['sourceSHA']==read(plan(n))['sourceSHA'],'量测版本不一致')
    i=next(o for t in d['boards']if t['uuid']==b['uuid']for o in t['objects']if o['id']==v['id'])
    src=read(path(n));foot=next((q for q in src['docs']if q['type']=='FOOTPRINT' and q['uuid']==i['foot']),None)
    silk={}
    if foot:
        from space_measure import paths,convert
        tr=convert(v)
        with zipfile.ZipFile(rawpath(src))as z:
            for (typ,_),(k,h,r) in active(selected(z,foot)).items():
                if typ=='POLY' and r.get('layerId') in (3,4):
                    pts=[tr(*p)for s in paths(r) for p in s]
                    if pts:silk[k]=extent(pts)
    return dict(v,silkPolyEnvelope=extent(pt for a in silk.values()for pt in corners(a)),silkRows=list(silk),
                warning='丝印与48层本体都可能只画了部分图形。请从机械图核真实占地。',foot=i['foot'],confirmed=i['confirmed'],holes=[h for h in b['holes']if h['id']==v['id']],
                markers=[x for x in b['markers'] if x.get('owner')==v['id']],note='mil，顶视。edgeDist 为实例锚点到最近轮廓的距离。')
def summary(b):
    out=b['outline'];return dict(**sub(b,'code board title boardTitle uuid layers panel stats occupancy'),outline=sub(out,'mode bounds sizeMM areaMM2 rows unpaired failed uncertain'),
        regionScope=Counter(','.join(r.get('prohibitType')or [])or '未知'for r in b['regions']),
        objects=[[o['ref'],o['id'],o.get('layerId'),o['x'],o['y'],o['line']]for o in b['objects']])
def probe(b,side,coords):
    from space_measure import Polygon,box,Point
    z=b['outline']
    require(z['mode']=='EXACT_JOIN' and not b['panel'],'非独立直接闭合板框，拒绝试探')
    require(all(math.isfinite(t) for t in coords) and coords[0]<coords[2] and coords[1]<coords[3],'坐标错误')
    outline=Polygon(z['rings'][0],z['rings'][1:]);p=box(*coords)
    hits=[];uncertain=[]
    if not outline.contains_properly(p):hits.append('板边或内槽')
    for a in b['objects']:
        if a.get('layerId')!=side:continue
        if not a['span']:uncertain.append(a['id']);continue
        if p.intersects(box(*a['span'])):hits.append('同面投影 '+a['ref']+' '+a['id'])
    for h in b['holes']:
        v=h['shape'];w=v.get('width');l=v.get('height')
        if not w or not l:uncertain.append(h['line']);continue
        if p.distance(Point(h['at']))<=math.hypot(w,l)/2:hits.append('钻孔包络 '+str(h['id'])+' 行 '+str(h['line']))
    for a in b['markers']+b['regions']:
        if not a['geometry']:uncertain.append(a['line']);continue
        for pts in a['geometry']:
            r=extent(pts)
            if r and p.intersects(box(*r)):
                hits.append(('范围复核 层 '+str(a.get('layerId'))+' '+str(a.get('prohibitType')) if a['type']=='REGION' else '孔槽候选')+' 行 '+str(a['line']));break
    return dict(status='REVIEW' if hits else 'UNKNOWN',hits=hits,unknown=uncertain,
      note='仅筛候选。禁铜与禁放分开看。孔槽、区域用包围范围，未证实空白可用。未核自由焊盘铜形、过孔、线、装配、工具和净距。')
def check(data):
    from space_measure import Polygon,box,Point
    def ok(x):return num(x) and math.isfinite(x)
    require(data['unit']=='mm' and data['view']=='TOP_XY_UP','练习只收 mm、顶视、Y 向上')
    outline=data['outline']
    require(all(len(p)==2 and all(ok(t)for t in p)for p in outline) and len(outline)>=3,'板框坐标错误')
    board=Polygon(outline)
    require(board.is_valid and board.area>0,'无效板框')
    edge=data['edge'];gap=data['gap'];require(all(ok(x)and x>0 for x in (edge,gap)),'教学边距与间隙需正数')
    entries=[];fail=[];nms=set();over=[];margin={}
    for group in ['reserve','zones','channels']:
        require(isinstance(data[group],list),'输入需要数组')
        for item in data[group]:
            name,side=item['name'],item['face']
            require(name and name not in nms and side in ('T','B','BOTH'),'名称或面别不合法')
            nms.add(name)
            if 'circle' in item:
                x,y,r=item['circle'];require(group=='reserve' and all(ok(k)for k in (x,y,r))and r>0,'圆形机械禁区错误')
                geom=Point(x,y);radius=r
            else:
                a,b,c,d=item['box'];require(all(ok(k)for k in (a,b,c,d)) and a<c and b<d,'无效矩形')
                geom=box(a,b,c,d);radius=0
            space=board.boundary.distance(geom)-radius
            margin[name]=round(space,4)if board.covers(geom) else None
            allow=item.get('atEdge',False)
            require(type(allow)==bool and (not allow or (group=='reserve' and 'box' in item and board.boundary.intersection(geom).length>0)),name+' 仅明确接触边界的矩形预留可以标注 atEdge')
            if not board.covers(geom) or space+1e-8<(0 if allow else edge):fail.append([name,'越界、缺口或板边余量不足'])
            for n,s,p,t,g in entries:
                dist=geom.distance(p)-radius-t
                if side!=s and 'BOTH' not in (side,s):
                    if dist<=0:over.append([n,name])
                    continue
                if dist+1e-8<gap:fail.append([n,name,'重叠或间距不足',round(max(0,dist),4)])
            entries.append((name,side,geom,radius,group))
    require(data['zones'],'没有功能区')
    return dict(status='STOP' if fail else 'MODEL_ONLY',edgeMM=margin,conflicts=fail,oppositeReview=over,
                note='只验证输入占位和二维间隙。异面重叠另查高度、穿板件、装配与返修。通道为预留矩形，不证明电气可布。')
def main():
    pa=argparse.ArgumentParser(description=__doc__);subs=pa.add_subparsers(dest='task',required=True)
    subs.add_parser('check').add_argument('file',type=Path)
    for task in ('show','board','object','net','area','zone','probe'):
        p=subs.add_parser(task);p.add_argument('n',type=int)
        if task=='show':continue
        p.add_argument('board')
        if task in ('object','net'):p.add_argument('key')
        if task=='area':p.add_argument('line',type=int)
        if task=='zone':p.add_argument('page');p.add_argument('line',type=int)
        if task=='probe':p.add_argument('side',type=int,choices=(1,2));p.add_argument('xy',type=float,nargs=4)
    a=pa.parse_args();op=a.task
    if op=='check':
        require(a.file.resolve().is_relative_to(ROOT),'输入限工作区');r=check(json.loads(a.file.read_text('utf-8-sig')))
    elif op=='show':
        v=project(a.n)
        r=dict(**sub(v,'name uid no group sourceSHA'),boards=[dict(**sub(b,'code uuid boardTitle board title layers sheets'),**sub(b['outline'],'sizeMM mode'),stats=b['stats'])for b in v['boards']])
    else:
        b=get(a.n,a.board)
        if op=='object':r=detail(a.n,b,a.key)
        elif op=='board':r=summary(b)
        elif op=='net':
            r=findnet(b,a.key)
            data=read(graph(a.n));require(data['sourceSHA']==read(plan(a.n))['sourceSHA'],'图板脚证据版本不符')
            original=next(v for v in data['boards']if v['uuid']==b['uuid'])
            r['boardPins']=[sub(v,'id ref pad state line')for v in original['pins']if v['net']==a.key]
        elif op=='area':
            rows=[x for x in b['markers']+b['regions']if x['line']==a.line]
            require(rows,'无对应区域行，查看底稿')
            r=dict(areas=rows)
        elif op=='zone':r=zone(b,a.page,a.line)
        else:r=probe(b,a.side,a.xy)
        r.update(sheets=b['sheets'],pcbUUID=b['uuid'],groupID=b['board'],code=b['code'])
    print(json.dumps(r,ensure_ascii=False,indent=1,allow_nan=False))
    if r.get('status') in ('STOP','REVIEW','UNKNOWN'):raise SystemExit(2)
if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,TypeError,IndexError,OSError,ImportError)as exc:
        print('STOP',exc,file=sys.stderr);raise SystemExit(2)
