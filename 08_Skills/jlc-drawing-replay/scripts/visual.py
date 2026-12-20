"""Read-only typography lessons and named-row comparison."""
from visual_measure import *
import argparse
def fetch(n,code):
    x=load(n);v=read(f6(n));ms=read(mfile(n))
    require(all(x['uid']==a['uid'] and x['sourceSHA']==a['sourceSHA'] for a in (v,ms)),'工程版本')
    d=next((p for p in v['docs']if p['code']==code.upper()),None)
    require(d and any(all(d.get(k)==q.get(k)for k in ('uuid','sha256','board','code'))for q in x['docs']),'文档或板组')
    m=next(a for a in ms['docs']if a['uuid']==d['uuid'] and a['sha256']==d['sha256'])
    return d,m
def check(d,rows,axis,equal=False):
    require(len(set(rows))==len(rows)>=3,'请指定至少三个不同原行')
    by={a['line']:a for a in d['labels']}
    require(all(k in by for k in rows),'行不在本页文字中')
    aa=[by[k]for k in rows];a=aa[0]
    require(all(t['show']and t['placed']and caption(t).strip() for t in aa),'关闭、缺坐标或空白')
    require(all(t['layer']==a['layer'] and t['role']==a['role'] and style(t)==style(a) for t in aa),'不同层、角色或样式')
    require(all(rnd(t[axis])==rnd(a[axis])for t in aa),'锚点不共轴')
    z='xy'[axis=='x'];aa.sort(key=lambda t:t[z]);gaps=[rnd(v[z]-u[z])for u,v in zip(aa,aa[1:])]
    require(min(gaps)>0,'重复锚点')
    if equal:require(len(set(gaps))==1,'共轴但不等距 '+str(gaps))
    return dict(status='ANCHORS_ONLY',axis=axis,c=a[axis],layer=a['layer'],rows=[t['line']for t in aa],texts=[caption(t)for t in aa],gaps=gaps)
def main():
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=['show','row','check']);p.add_argument('n',type=int);p.add_argument('code');p.add_argument('rows',type=int,nargs='*');p.add_argument('--axis',choices=['x','y']);p.add_argument('--equal',action='store_true')
    a=p.parse_args();d,m=fetch(a.n,a.code)
    out=sub(d,'code uuid board sha256 stats')
    if a.cmd=='check':
        require(a.axis,'指定 --axis x 或 y');out.update(check(d,a.rows,a.axis,a.equal))
    elif a.cmd=='show':
        out.update(usable=m['count'],align=m['align'][:8],repeat=m['repeat'][:3],samples=[[t['line'],caption(t)[:50]]for t in d['labels']if t['show'] and t['placed']][:12])
    else:
        require(len(a.rows)==1,'指定一个原行')
        k=a.rows[0];t=next(t for t in d['labels']if t['line']==k)
        out.update(record=t,parent=d['objects'].get(t.get('parentId')),near=m['near'].get(str(k)),align=[g for g in m['align']if k in g['rows']])
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,OSError,StopIteration)as err:print('STOP',str(err) or '查无证据');sys.exit(2)
