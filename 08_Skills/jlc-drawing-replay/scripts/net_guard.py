"""单页改画前后的严格比对。只读 JSON，不更改网名。"""
import argparse, re, sys, json
from collections import defaultdict
from copy import deepcopy
from sheet_plan import read, require, local

def diff(a,b,where):
    if type(a) is not type(b):
        raise ValueError(where+' 数据类型不同')
    if isinstance(a,dict):
        bad=a.keys()^b.keys()
        require(not bad,where+' 字段增减 '+str(sorted(bad)[:6]))
        for key in a:diff(a[key],b[key],where+'/'+str(key))
    elif isinstance(a,list):
        require(len(a)==len(b),where+' 数量不同')
        for i,(x,y) in enumerate(zip(a,b)):diff(x,y,where+'/'+str(i))
    else:require(a==b,where+f' 预期 {a!r} 回读 {b!r}')

def parts(s):
    out={};seen=set()
    for x in s['c']:
        if x['componentType']!='part':continue
        uid=x['uniqueId']
        require(uid and uid not in seen and x['primitiveId'] and x['primitiveId'] not in out,'缺 ID、重复或多单元，不能套用单页检查')
        seen.add(uid)
        require(s['net']['components'][uid]['props']['Designator']==x['designator'],'位号或身份不一致 '+uid)
        out[x['primitiveId']]={k:v for k,v in x.items() if k not in ('x','y','rotation','mirror')}
    require(seen==set(s['net']['components']) and bool(seen),'器件覆盖不全，跨页或多单元需另查')
    return out

def groups(s):
    names=defaultdict(set);off=set();refs=set()
    d=s['doc']
    require(d.get('documentType')==1 and d.get('uuid') and d.get('parentProjectUuid')==s['net']['projectId'] and s['net']['projectId'],'原理图身份或工程号不符')
    for uid,c in s['net']['components'].items():
        props=c['props'];ref=props['Designator']
        require(ref and ref not in refs and uid==props['Unique ID'] and c['pinInfoMap'],'有空脚表、重复位号或 UID 不符 '+str(uid))
        refs.add(ref)
        for j,p in c['pinInfoMap'].items():
            k=(uid,ref,j)
            require(isinstance(j,str) and j and j==p['number'] and isinstance(p['net'],str),'脚号或网络字段错误 '+str(k))
            if p['net']:names[p['net']].add(k)
            else:off.add(k)
    require(bool(names),'空网表')
    return {frozenset(g):name for name,g in names.items()},off

def nc(s):
    rows={};docs=[]
    for line in s['source'].splitlines():
        if not line.strip():continue
        h,v=line.split('||',1)
        h=json.loads(h);v=v.removesuffix('|')
        if h['type']=='DOCHEAD':
            hd=json.loads(v)
            docs.append((hd.get('docType'),hd.get('uuid')))
        elif h['type']=='ATTR':
            if v:rows[h['id']]=json.loads(v)
            else:rows.pop(h['id'],None)
    require(docs==[('SCH_PAGE',s['doc']['uuid'])],'源页和当前页不符')
    return sorted((o['parentId'],o.get('value')) for o in rows.values() if o.get('key')=='NO_CONNECT')

def compare(before,after,allow=None):
    allow={} if allow is None else allow
    require(isinstance(allow,dict),'名称表必须是 JSON 对象')
    for key in ('parentProjectUuid','uuid','documentType'):diff(before['doc'][key],after['doc'][key],key)
    for snap in (before,after):
        require(isinstance(snap['net'].get('designRule',{}).get('netRule'),dict) and snap['net']['designRule']['netRule'],'缺少网络规则')
        require(isinstance(snap['net']['designRule'].get('trackPhysics'),dict) and snap['net']['designRule']['trackPhysics'],'缺少物理规则')
        require(all(key in snap['net'] for key in ['version','differentialPair','netClass','equalLengthNetGroup','differentialPairGroups']),'网表结构不完整')
    a,empty=groups(before);b,blank=groups(after)
    diff(parts(before),parts(after),'器件')
    diff(sorted(empty),sorted(blank),'悬空脚')
    diff(nc(before),nc(after),'NC 标记')
    if a.keys()!=b.keys():
        def endpoints(g):return {e:others for others in g for e in others}
        x,y=endpoints(a),endpoints(b)
        bad=[ref+'.'+pin for uid,ref,pin in sorted(x.keys()|y.keys()) if x.get((uid,ref,pin))!=y.get((uid,ref,pin))]
        raise ValueError('物理端点连接变化 '+', '.join(bad[:24]))
    changed={a[k]:b[k] for k in a if a[k]!=b[k]}
    diff(changed,allow,'实际网名变化和逐项准许表')
    left=deepcopy(before['net'])
    for g in a:
        old,new=a[g],b[g]
        if new==old:continue
        require(re.fullmatch(r'\$\d+N\d+',old) and new.strip() and new not in a.values(),'原命名网或原有目标名不得改 '+old)
        for uid,ref,pin in g:left['components'][uid]['pinInfoMap'][pin]['net']=new
        rules=left['designRule']['netRule']
        require(rules[old]['net']==old and new not in rules, '规则原索引异常 '+old)
        rules[new]=rules.pop(old);rules[new]['net']=new
    diff(left,after['net'],'完整网表')
    for snap in (before,after):
        require(isinstance(snap['drc'],list),'原生检查缺失。应另跑 DRC 并取回结果')
        ps=snap['status']
        require(ps.get('ok') is True and ps['value']['pendingDocs']==[] and ps['value']['pendingManifest'] is False,'尚未持久化或状态未知')
    diff(before['drc'],after['drc'],'DRC 消息')
    return dict(components=len(parts(after)),networks=len(b),pins=sum(map(len,b))+len(blank),unconnected=len(blank),
                ncMarkers=len(nc(after)),drc=len(after['drc']),changes=changed)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('before');ap.add_argument('after')
    ap.add_argument('--map',help='仅用于已批准的自动编号变化，原名到目标名的逐项字典')
    o=ap.parse_args()
    require(local(o.before)!=local(o.after),'两份路径相同')
    z=compare(read(o.before),read(o.after),read(o.map) if o.map else None)
    print('SNAPSHOTS_ONLY',json.dumps(z,ensure_ascii=False))
if __name__=='__main__':
    try:main()
    except (OSError,TypeError,KeyError,ValueError,AttributeError,IndexError) as e:sys.exit('未通过 '+str(e))
