"""Read-only inspection and verification of user-specified original copper rows. Never searches for routes."""
from route_scan import *
import argparse
def board(n,c):
    src=load(n);a=read(file5(n))
    require(src['sourceSHA']==a['sourceSHA'] and src['uid']==a['uid'],'源包版本不符')
    b=next((b for b in a['boards'] if b['code']==c.upper()),None)
    require(b and any(all(b[k]==q.get(k) for k in ('code','board','uuid','sha256')) for q in src['docs']),'板号或板组不符')
    return b
def endpoint(v,key):
    ref,pin=key.rsplit('.',1)
    if ref.startswith('@'):
        free=[p for p in v['extra']if p[1]==ref[1:] and str(p[5])==pin]
        require(len(free)==1 and free[0][2] in (1,2,12),'自由焊盘不唯一或层未知')
        p=free[0]
        return [ref,ref,pin,p[2],p[3:5]]
    ps=[p for p in v['pads'] if ref in (p[0],p[1])and pin==p[2]]
    require(len(ps)==1,key+' 未唯一命中本网络的配对焊盘')
    require(ps[0][3] in (1,2),'仅校验表面焊盘中心，通孔脚另核')
    return ps[0]
def verify(v,start,end,rows):
    require(start!=end and rows and len(set(rows))==len(rows),'需给不同端点与不重复的原行')
    src=endpoint(v,start);dst=endpoint(v,end)
    require(src[0:3]!=dst[0:3],'相同焊盘')
    at=src[4];layer=src[3];tracks={s[0]:s for s in v['tracks']};vias={s[0]:s for s in v['vias']}
    if layer==12:layer=tracks[rows[0]][2]if rows[0] in tracks else None
    total=0;steps=[]
    for j,k in enumerate(rows):
        if k in vias:
            t=vias[k];nxt=tracks.get(rows[j+1]) if j+1<len(rows) else None
            require(j>0 and nxt and rows[j-1]in tracks and t[2:4]==at and layer!=nxt[2] and layer in t[-1] and nxt[2]in t[-1],f'行 {k} 换层断续')
            require(t[6]=='NORMAL' and not t[7] and {layer,nxt[2]}=={1,2},'孔型、跨层或未用层需回查')
            steps.append([k,'孔位重合',at,layer,nxt[2],t[4],t[5]]);layer=nxt[2];continue
        require(k in tracks,f'行 {k} 不属于本网络的铜线或过孔')
        t=tracks[k];a=t[4:6];b=t[6:8];typ,length=classify(t)
        require(length and layer==t[2] and at in (a,b),f'行 {k} 层、端点或长度不匹配')
        other=b if a==at else a
        steps.append([k,typ,layer,t[3],at,other,round(length,5),t[8] if a==at or t[8] is None else -t[8]])
        at=other;total+=length
    require(at==dst[4]and dst[3] in (12,layer),'未到指定终点同层脚心')
    return dict(status='ROW_GEOMETRY_ONLY',start=start,end=end,steps=steps,planarMil=round(total,5),projectionMil=dist(src[4],dst[4]),note='只核输入原行的端点和层，未计孔筒、铜面与回流，不能作为通断或工艺验收。')
def main():
    pa=argparse.ArgumentParser();pa.add_argument('op',choices=['list','net','pad','verify']);pa.add_argument('n',type=int);pa.add_argument('pcb');pa.add_argument('key',nargs='?');pa.add_argument('--ends',nargs=2);pa.add_argument('--rows',type=int,nargs='+')
    a=pa.parse_args();b=board(a.n,a.pcb);ns=b['nets'];r=sub(b,'code uuid board boardTitle layers')
    if a.op=='list':
        r['nets']=[[name,len(v['tracks']),len(v['vias']),len(v['pads']),v['length']]for name,v in ns.items()]
    elif a.op=='pad':
        require(a.key,'请给位号或 ID')
        r['pins']=[[name,p]for name,v in ns.items()for p in v['pads']if a.key in (p[0],p[1])]
        require(r['pins'],'没有已匹配的脚')
    else:
        require(a.key and a.key in ns,'精确网名不存在或为空')
        v=ns[a.key];r['name']=a.key
        if a.op=='net':r.update(v)
        else:
            require(a.ends and a.rows,'需 --ends 起脚 终脚 和 --rows 原行序列')
            r.update(verify(v,*a.ends,a.rows))
    print(json.dumps(r,ensure_ascii=False,indent=1,allow_nan=False))
if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,OSError,TypeError)as e:
        print('STOP',e,file=sys.stderr);raise SystemExit(2)
