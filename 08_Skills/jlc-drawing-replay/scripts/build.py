"""离线建立逐工程测量档案，保留缺失记录。"""
from model import *
import sys,traceback,concurrent.futures
def build(x):
    try:
        if not rawpath(x).is_file():return dict(**x,state='MISSING')
        if path(x['no']).is_file():
            d=read(path(x['no']))
            if sha(rawpath(x).read_bytes())!=d['sourceSHA']:raise ValueError('源包改变，需另存版本')
        if not path(x['no']).is_file() or '--refresh' in sys.argv:
            d=analyze(x)
            write(path(x['no']),d)
        s=[v for v in d['docs'] if v['type']=='SCH_PAGE'];b=[v for v in d['docs'] if v['type']=='PCB']
        def n(a):return sum(len(v['measure']['parts']) for v in a)
        def total(a,t):return sum(v['active'].get(t,0) for v in a)
        state='NO-DOC' if not s+b else 'NO-REF' if not n(s+b) else 'INDEXED'
        return dict(**{**x,'name':d['name']},state=state,sch=len(s),pcb=len(b),sRef=n(s),bRef=n(b),
                    wires=total(s,'WIRE'),via=total(b,'VIA'),arcs=total(b,'ARC'),pours=total(b,'POUR'),
                    arrays=sum(len(v['measure']['arrays']) for v in s+b),lines=sum(sum(v['measure']['directions'].values()) for v in b),
                    records=d['records'],sourceSHA=d['sourceSHA'])
    except Exception:
        traceback.print_exc();return dict(**x,state='ERROR')
if __name__=='__main__':
    catalog=[]
    with concurrent.futures.ProcessPoolExecutor(3) as pool:
        for v in pool.map(build,read(OUT/'来源.json')):
            catalog.append(v);print(v['no'],v['state'],v.get('records'),flush=True)
    write(OUT/'目录.json',catalog)
    print(Counter(x['state'] for x in catalog))
    if any(x['state']=='ERROR' for x in catalog):sys.exit(1)
