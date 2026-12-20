"""只读导出本机 ai训练集。仅使用官方 CLI 创建的隐藏会话。"""
import base64,contextlib,concurrent.futures,io,json,os,re,subprocess,sys,time,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'02_抽取数据/JLC_图板复现库'
TEMP=OUT/'.工作缓存'
RAW=OUT/'原始工程'
LIB=ROOT/'000_JLC/原理图设计_Skill/综合训练集'
for d in (RAW,TEMP):
    d.mkdir(exist_ok=True,parents=True)
    if not d.resolve().is_relative_to(ROOT): raise ValueError(d)
os.environ.update(TEMP=str(TEMP),TMP=str(TEMP),TMPDIR=str(TEMP))
EXE=os.environ.get('LCEDA_CLI') or 'lceda-pro'
def read(p):return json.loads(p.read_text('utf8'))
def cli(*args,code=''):
    r=subprocess.run([EXE,*args],input=code.encode(),capture_output=True,timeout=240)
    info=json.loads(r.stdout.decode().strip())
    if not info.get('ok'):raise RuntimeError(str(info.get('error'))[:350])
    return info['value']
def invoke(sid,code):
    return cli('invoke','--session',sid,'--code-file','-','--timeout','210000',code=code)
@contextlib.contextmanager
def session():
    if cli('mode','query').get('mode')!='ONLINE': raise RuntimeError('必须为 ONLINE')
    r=cli('open','--headless')
    assert r['headless']
    sid=r['sessionId']
    try:
        time.sleep(3)
        assert any(s['sessionId']==sid and s.get('headless') and s['status']=='alive' and s['origin']=='cli' for s in cli('session','list'))
        yield sid
    finally:cli('session','close','--session',sid,'--destroy')
def manifest():
    folders=read(LIB/'归档记录/分类回读.json')
    initial=read(LIB/'归档记录/移动前.json')
    idx={x['uuid']:i for i,x in enumerate(initial,1)}
    stored=read(OUT/'来源.json') if (OUT/'来源.json').exists() else []
    known={x['uid']:x for x in stored}
    entries=list(stored)
    for group,(_,ids) in folders.items():
        for k,uid in enumerate(ids,1):
            if uid in known:continue
            base={'Buckboost训练集':10000,'STM32芯片训练集':20000}.get(group)
            no=idx.get(uid) or (max([base]+[a['no'] for a in entries if base<a['no']<base+10000])+1 if base else None)
            if no is None:continue
            assert re.fullmatch('[0-9a-f]{32}',uid)
            entries.append(dict(no=no,uid=uid,group=group,name=initial[no-1]['friendlyName'] if no<=len(initial) else None))
    assert len({x['no'] for x in entries})==len(entries)
    entries.sort(key=lambda x:x['no'])
    if entries!=stored:
        tmp=TEMP/'manifest.part'
        tmp.write_text(json.dumps(entries,ensure_ascii=False,indent=1),'utf8')
        tmp.replace(OUT/'来源.json')
    return entries
def rawpath(x):return RAW/(str(x['no']).zfill(3)+'_'+x['uid']+'.epro2')
def save(x,data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None and any(n.endswith('.epru') for n in z.namelist())
        n=json.loads(z.read('project2.json')).get('title','')
    p=rawpath(x)
    if p.exists():return
    q=TEMP/(x['uid']+'.part')
    q.write_bytes(data)
    q.replace(p)
    print('OK',x['no'],len(data),str(n)[:70],flush=True)
def worker(entries):
    if not entries:return
    with session() as sid:
        for j in range(0,len(entries),3):
            group=entries[j:j+3]
            try:
                info=invoke(sid,"""const ids=%s,bag=globalThis.__trainingArchive={};let errors={};
for(const id of ids){try{const f=await eda.sys_FileManager.getProjectFileByProjectUuid(id,'reference',undefined,'epro2');if(!f?.size)throw Error('empty');bag[id]=f}catch(e){errors[id]=String(e)}}
return {sizes:Object.fromEntries(Object.entries(bag).map(([id,b])=>[id,b.size])),errors}"""%json.dumps([x['uid'] for x in group]))
                for i,e in info['errors'].items():print('SKIP',i,e,flush=True)
                for chunk in batches(info['sizes']):
                    parts=invoke(sid,"""const bag=globalThis.__trainingArchive,info=%s,ret=[];for(const [k,start,end] of info){
const b=bag[k];let a=new Uint8Array(await b.slice(start,end).arrayBuffer()),txt='';
for(let n=0;n<a.length;n+=32768)txt+=String.fromCharCode(...a.subarray(n,n+32768));ret.push(btoa(txt));if(end===b.size)delete bag[k]}
return ret"""%json.dumps(chunk))
                    for (u,l,h),part in zip(chunk,parts):
                        if l==0:buf=bytearray()
                        assert len(buf)==l
                        buf.extend(base64.b64decode(part,validate=True))
                        assert len(buf)==h
                        if h==info['sizes'][u]:save(next(x for x in group if x['uid']==u),buf)
            except Exception as e:print('RETRY',[x['no'] for x in group],repr(e),flush=True)
def batches(sizes):
    items=[];cap=5800000;left=cap
    for uid,n in sizes.items():
        k=0
        while k<n:
            end=min(k+left,n);items.append((uid,k,end));left-=end-k;k=end
            if not left:yield items;items=[];left=cap
    if items:yield items
if __name__=='__main__':
    a=manifest()
    wanted={int(n) for n in sys.argv[1:]}
    todo=[x for x in a if not rawpath(x).exists() and (not wanted or x['no'] in wanted)]
    print('total',len(a),'pending',len(todo),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        jobs=[pool.submit(worker,todo[i::3]) for i in range(3)]
        for j in jobs:j.result()
    print('missing',[x['no'] for x in a if not rawpath(x).exists()])
