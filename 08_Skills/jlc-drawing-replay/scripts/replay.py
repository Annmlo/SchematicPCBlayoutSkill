"""按档案边界还原 EPRU 文档。对每个 ZIP 成员独立回读，拒绝空集合或改动。"""
import io,sys,concurrent.futures,itertools
from model import *
def load(n):
    x=next((v for v in read(OUT/'目录.json') if v['no']==n),None)
    if not x:raise ValueError(f'目录中无编号 {n}')
    if x['state'] in ('MISSING','ERROR'):raise ValueError(f"{n} {x['state']}，没有可核对的档案")
    d=read(path(n))
    if d['uid']!=x['uid'] or d['no']!=n or x['sourceSHA']!=d['sourceSHA'] or sha(rawpath(d).read_bytes())!=d['sourceSHA']:
        raise ValueError('编号或源包摘要变化，停止使用旧档案')
    return d
def verify(d,file):
    with zipfile.ZipFile(file) as z:
        if Counter(i.filename for i in z.infolist())!=Counter(a[0] for a in d['members']):
            raise ValueError('ZIP 成员名称或数量变化')
        seen=Counter()
        for name,size,digest in d['members']:
            m=[i for i in z.infolist() if i.filename==name][seen[name]]
            seen[name]+=1
            if m.file_size==size and sha(z.read(m))==digest:continue
            if name.endswith('.epru'):
                with zipfile.ZipFile(rawpath(d)) as src,src.open(name) as a,z.open(m) as b:
                    for k,(ref,actual) in enumerate(itertools.zip_longest(a,b),1):
                        if ref==actual:continue
                        doc=next((v for v in d['docs'] if v['first']<=k<=v['last']),None)
                        who=split(ref)[0] if ref else {}
                        raise ValueError(f"{doc['code'] if doc else 'EOF'} 第{k}行，预期 {who.get('type')} {who.get('id')}，源记录与回读不一致")
            raise ValueError(f'成员不一致 {name}')
    return dict(no=d['no'],state='PASS',records=d['records'],documents=len(d['docs']),members=len(d['members']),sourceSHA=d['sourceSHA'])
def reconstruct(d,out,tape=None):
    with zipfile.ZipFile(rawpath(d)) as src,zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as dest:
        name=entry(src)
        for member in src.infolist():
            if member.filename!=name:
                dest.writestr(member.filename,src.read(member));continue
            with src.open(member) as a,dest.open(name,'w') as b:
                line=0
                for doc in d['docs']:
                    if doc['offset']!=a.tell() or line+1!=doc['first']:raise ValueError('档案分段失配')
                    buf=a.read(doc['size'])
                    if sha(buf)!=doc['sha256']:raise ValueError(doc['code']+' 哈希不符')
                    if tape:
                        restored=io.BytesIO()
                        for raw in io.BytesIO(buf):
                            h,v=split(raw);line+=1
                            kind=h['type']
                            payload=json.loads(v) if v else None
                            item={'line':line,'doc':doc['code'],'type':kind,'id':h.get('id'),'raw':raw.decode('utf8')}
                            s=json.dumps(item,ensure_ascii=False,separators=(',',':'))
                            tape.write(s+'\n')
                            restored.write(json.loads(s)['raw'].encode('utf8'))
                        buf=restored.getvalue()
                    else:
                        line+=buf.count(b'\n')+int(bool(buf) and not buf.endswith(b'\n'))
                    if doc['last']!=line:raise ValueError('原始行数不符')
                    b.write(buf)
                if line!=d['records'] or a.read(1):raise ValueError('未覆盖完整文档流')
    if hasattr(out,'seek'):out.seek(0)
    return verify(d,out)
def one(n):
    try:return reconstruct(load(n),io.BytesIO())
    except Exception as e:return dict(no=n,state='ERROR',error=repr(e))
def batch():
    catalog=read(OUT/'目录.json')
    ns=[x['no'] for x in catalog if x['state']!='MISSING']
    with concurrent.futures.ProcessPoolExecutor(3) as pool:
        r=list(pool.map(one,ns))
    r.extend(dict(no=x['no'],state='MISSING') for x in catalog if x['state']=='MISSING')
    write(OUT/'全量复现核验.json',sorted(r,key=lambda x:x['no']))
    print(Counter(a['state'] for a in r))
    if any(a['state']=='ERROR' for a in r):
        print([a for a in r if a['state']=='ERROR'][:3]);sys.exit(1)
if __name__=='__main__':batch()
