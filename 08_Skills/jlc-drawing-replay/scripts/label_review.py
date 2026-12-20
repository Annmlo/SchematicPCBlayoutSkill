"""逐处展开原生 NET 属性，列出待核证据。不会改动 EDA。"""
import argparse,sys,json,math
from sheet_plan import read,local,require,dump

def build(s,rails):
    doc=s['doc']
    require(doc['parentProjectUuid']==s['net']['projectId'] and doc['uuid'],'项目身份不一致')
    wires={w['primitiveId']:w for w in s['w']}
    require(bool(wires) and len(wires)==len(s['w']),'无导线或重复线 ID')
    flags={c['net']for c in s['c']if c['componentType']=='netflag'}
    require(rails and flags<=set(rails) and all(k.strip()for k in rails),'电源地清单须覆盖已知符号 '+str(flags))
    attr={};pages=[]
    for line in s['source'].splitlines():
        if not line.strip():continue
        a,b=line.split('||',1);h=json.loads(a);b=b.removesuffix('|')
        if h['type']=='DOCHEAD':
            d=json.loads(b);pages.append((d['docType'],d['uuid']))
        if h['type']=='ATTR':
            if b:attr[h['id']]=json.loads(b)
            else:attr.pop(h['id'],None)
    require(pages==[('SCH_PAGE',doc['uuid'])],'源文档与页不符')
    end={}
    for uid,c in s['net']['components'].items():
        for no,p in c['pinInfoMap'].items():
            if p['net']:end.setdefault(p['net'],[]).append(c['props']['Designator']+'.'+no)
    require(end and set(rails)<=end.keys(),'电源清单含网表未见的名称')
    result=[];unknown=[];seen=set()
    for key,v in attr.items():
        if v.get('key')!='NET' or not v.get('value'):continue
        n=v['value']; pid=v['parentId']
        if pid not in wires:
            unknown.append([key,pid,'非导线 NET 属性，另查作用域和父对象']);continue
        seen.add(pid)
        w=wires[pid]
        require(n==w['net'] and n in end, 'NET 与实际导线或端点冲突 '+pid)
        state='电源地普通标签' if n in rails else '待举证'
        if v.get('valueVisible') is not True:
            state='隐藏或可见性未知，查是否为命名属性'
        item=dict(id=key,wire=pid,net=n,visibility=v.get('valueVisible'),segments=w['line'],physicalPins=sorted(end[n]),status=state)
        result.append(item)
    for pid,w in wires.items():
        if w.get('net') and pid not in seen:unknown.append([pid,'有名线缺对应 NET 属性'])
    for c in s['c']:
        if c['componentType'] not in ('part','netflag','sheet'):unknown.append([c['primitiveId'],c['componentType'],'查端口与非标准对象'])
    return dict(project=doc['parentProjectUuid'],page=doc['uuid'],rails=sorted(set(rails)),
                ordinaryPower=sum(r['status']=='电源地普通标签'for r in result),
                visibleSignals=sum(r['status']=='待举证'for r in result),unknown=unknown,
                items=result)

def worklist(source):
    return {**source,'review':{i['id']:dict(local=None,remote=None,attempts=[],obstruction='',detour=[],crossings=[],evidence='')for i in source['items']if i['status']=='待举证'}}

def review(source,log):
    require({k:v for k,v in log.items() if k!='review'}==source,'证据来自另一版本或原始数据被改动')
    require(not source['unknown'],'有未分类图元，请单独取证')
    require(source['ordinaryPower']==0,'电源地普通标签须处理')
    require(all(o['status']=='待举证'for o in source['items']),'隐藏属性需另行人工追溯')
    require(set(log['review'])==set(worklist(source)['review']),'标签清单不完整')
    for i in source['items']:
        k=i['id'];r=log['review'][k]
        prefix=f"{i['net']} / {k} "
        require(r['local']!=r['remote'] and all(r[v]in i['physicalPins'] for v in ('local','remote')),prefix+'端点未核')
        require(isinstance(r['attempts'],list) and len(set(r['attempts']))>=2 and all(v.strip() for v in r['attempts']),prefix+'缺直连或重排记录')
        path=r['detour']
        require(r['obstruction'].strip() and len(path)>=3 and r['evidence'].strip(),prefix+'缺绕行对象、路径或原生证据')
        def point(p):return isinstance(p,list) and len(p)==2 and all(type(z)in (int,float) and math.isfinite(z)for z in p)
        require(all(point(p)for p in path) and all((a==x)^(b==y)for (a,b),(x,y)in zip(path,path[1:])),prefix+'绕行坐标异常')
        ids={a['wire']for a in r['crossings']}
        require(len(ids)>=2 and i['wire']not in ids and all(point(u['at'])for u in r['crossings']),prefix+'需两条不同交叉线和坐标')
    return len(source['items'])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('snapshot')
    p.add_argument('--rails',nargs='+',required=True)
    m=p.add_mutually_exclusive_group()
    m.add_argument('--out');m.add_argument('--review')
    v=p.parse_args()
    raw=read(v.snapshot)
    s=build(raw,v.rails)
    print('REVIEW_REQUIRED','可见信号',s['visibleSignals'],'普通电源地标签',s['ordinaryPower'],'其他待核',len(s['unknown'])+sum(i['visibility'] is not True for i in s['items']))
    if v.out:
        f=local(v.out)
        require(f.suffix=='.json' and not f.exists(),'用新 JSON 路径，保留旧记录')
        with f.open('x',encoding='utf8')as q:q.write(dump(worklist(s)))
    if v.review:
        log=read(v.review)
        qty=review(s,log)
        geom(raw,s,log)
        print('RECORDS_ONLY',qty,'记录已填，绕行必要性、真实渲染及其他端口另核')
    if s['ordinaryPower'] or s['unknown'] or any(i['visibility'] is not True for i in s['items']):
        raise ValueError('存在普通电源地标签、隐藏属性或未知对象，请逐项核实')

def geom(raw,source,log):
    wires={w['primitiveId']:w for w in raw['w']}
    def on(p,a,b):
        return ((a[0]==b[0]==p[0] and min(a[1],b[1])<=p[1]<=max(a[1],b[1])) or
                (a[1]==b[1]==p[1] and min(a[0],b[0])<=p[0]<=max(a[0],b[0])))
    def cross(p,a,b,c,d):
        return on(p,a,b) and on(p,c,d) and p not in (a,b,c,d) and ((a[0]==b[0])!=(c[0]==d[0]))
    for i in source['items']:
        r=log['review'][i['id']]; path=r['detour']
        for u in r['crossings']:
            w=wires[u['wire']]
            require(w.get('net')!=i['net'],'不能把同一有名网络当其他交叉线')
            t=w['line']
            require(len(t)%4==0 and any(cross(u['at'],a,b,t[j:j+2],t[j+2:j+4]) for a,b in zip(path,path[1:]) for j in range(0,len(t),4)),i['id']+' 记录的坐标不在正交交叉处')
if __name__=='__main__':
    try:main()
    except (ValueError,TypeError,KeyError,OSError,IndexError,AttributeError) as e:sys.exit('待核 '+str(e))
