"""Lock pad identities before comparing a local orientation or a proposed pose."""
from place_scan import *
import argparse
def board(n,code):
    src=load(n);a=read(data(n))
    require(src['sourceSHA']==a['sourceSHA']and a['uid']==src['uid'],'归档版本不符')
    b=next((b for b in a['boards'] if b['code']==code.upper()),None)
    require(b and any(all(b[k]==q.get(k) for k in ('code','board','uuid','sha256'))for q in src['docs']),'板号或板组不符')
    return b
def one(b,key):
    a=[x for i,x in b['objects'].items() if i==key or x['ref'].casefold()==key.casefold()]
    require(len(a)==1,'重号或缺位号，使用板上对象 ID');return a[0]
def pin(c,key):
    v=[a for a in c['pads'] if a['pin']==key]
    require(len(v)==1,c['ref']+'.'+key+' 无唯一已确认的焊盘，回查原包')
    return v[0]
def pairs(b,c,targets,pose=None):
    require(not c['locked'] and c['role']=='支路候选','锁定或非普通支路，保留原位')
    require(len(c['pads'])==2 and not c['unresolved'] and len(set(x['net']for x in c['pads']))==2,'需要两个独立已核端点')
    require(b['outline']=='EXACT_JOIN' and c['inside'] and not b['panel'],'板框、拼板或板外实例待核')
    x,y,angle=pose if pose is not None else [c['x'],c['y'],((c['angle'] or 0)+180)%360]
    require(all(math.isfinite(t)for t in [x,y,angle]),'非有限坐标')
    t=math.radians(angle-(c['angle']or 0));res=[]
    require(len(targets)==2,'必须给两个对端')
    for dest in targets:
        ref,k=dest.rsplit('.',1);peer=one(b,ref);q=pin(peer,k)
        require(peer['id']!=c['id'] and peer['inside'],'目标为自身或板外')
        p=next((u for u in c['pads'] if u['net']==q['net']),None)
        require(p and all(a['net']!=p['net']for a in res),'网名不符或重复使用同一端')
        dx=p['at'][0]-c['x'];dy=p['at'][1]-c['y']
        alt=xy3([x+dx*math.cos(t)-dy*math.sin(t),y+dx*math.sin(t)+dy*math.cos(t)])
        old=dist(p['at'],q['at']);new=dist(alt,q['at'])
        res.append(dict(net=p['net'],pin=p['pin'],row=p['row'],target=dest,targetRow=q['row'],faces=[c['layerId'],peer['layerId']],at=p['at'],candidate=alt,to=q['at'],originalMil=old,trialMil=new,deltaMil=round(new-old,4)))
    return dict(status='GEOMETRY_ONLY',candidate=[x,y,angle],pairs=res,note='固定同网脚号的二维距离。须另核机械、极性、面别、网表和实际返回路径，不能据此移动。')
def main():
    p=argparse.ArgumentParser();p.add_argument('task',choices=['list','part','compare','net'])
    p.add_argument('number',type=int);p.add_argument('pcb');p.add_argument('key',nargs='?')
    p.add_argument('--to',nargs=2);p.add_argument('--pose',type=float,nargs=3)
    a=p.parse_args();b=board(a.number,a.pcb);obs=b['objects']
    r=sub(b,'code uuid board boardTitle outline panel')
    if a.task=='list':r['rows']=[[k,c['ref'],c['layerId'],c['role'],len(c['pads'])]for k,c in obs.items()]
    elif a.task=='net':
        r['ends']=[[k,c['ref'],c['layerId'],t] for k,c in obs.items()for t in c['pads']if t['net']==a.key];require(r['ends'],'无可定位端点')
    else:
        require(a.key,'需要位号或ID');c=one(b,a.key)
        r.update(part=c,peers={t['peer']:obs[t['peer']]['ref'] for t in c['comparisons']})
        if a.task=='compare':
            require(a.to,'--to 指定两个具体脚号')
            lib=read(raw(a.number))['libs'][c['foot']]
            require(len(lib['pads'])==2,'封装非两焊盘')
            r.update(pairs(b,c,a.to,a.pose))
            frame=next(v['outline']for v in read(plan(a.number))['boards']if v['uuid']==b['uuid'])
            face=Polygon(frame['rings'][0],frame['rings'][1:])
            require(face.is_valid and all(face.contains(Point(x)) for x in [r['candidate'][:2]]+[p['candidate']for p in r['pairs']]),'候选锚点或名义脚心越界、碰边或落入内槽')
    print(json.dumps(r,ensure_ascii=False,indent=1,allow_nan=False))
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,TypeError,OverflowError)as exc:
        print('STOP',exc,file=sys.stderr);raise SystemExit(2)
