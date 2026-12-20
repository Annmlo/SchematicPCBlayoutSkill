"""从冻结的嘉立创工程提取版式证据，不打开 EDA。"""
from collections import Counter
from html import unescape
from pathlib import Path
import json, zipfile
from model import OUT, values, active, lookup, rawpath, read, selected
from replay import load

HOME=Path(__file__).resolve().parents[3]
EX=HOME/'10_设计范例/统一原理图画法'

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def page(d,code):
    item,=[i for i in d['docs'] if i['code']==code]
    with zipfile.ZipFile(rawpath(d)) as z:
        return item,active(selected(z,item))

def typed(rows,t):
    return [(k,h.get('id'),v) for k,h,v in rows.values() if h['type']==t]

def box(v):
    xx=sorted([v['dotX1'],v['dotX2']])
    yy=sorted([-v['dotY1'],-v['dotY2']])
    return [xx[0],yy[1],xx[1],yy[0]]

def inside(a,b):
    l,t,r,f=a
    return l>=b[0] and t<=b[1] and r<=b[2] and f>=b[3]

def paper(d,rows):
    attrs,parts,_=lookup(rows)
    ref,=[i for i,v in parts.items() if 'Page Size' in attrs[i] and 'Device' in attrs[i]]
    device=attrs[ref]['Device']['value']
    dev,=[v for v in d['docs'] if v['uuid']==device and v['type']=='DEVICE']
    meta,=typed(page(d,dev['code'])[1],'META')
    sym,=[v for v in d['docs'] if v['uuid']==meta[2]['attributes']['Symbol'] and v['type']=='SYMBOL']
    return dict(title=dev['title'],instance=ref,device=device,symbol=sym['uuid'],code=sym['code'],
                rectangles=[[k,box(o)]for k,i,o in typed(page(d,sym['code'])[1],'RECT')])

def measure(d,code,board):
    doc,rows=page(d,code)
    pcb,br=page(d,board)
    require(doc['board'] and doc['board']==pcb['board'],'板组不一致')
    def uid(r):
        a,parts,_=lookup(r)
        mapped=[values(v,a[i]) for i,v in parts.items()]
        return [m.get('Unique ID') for m in mapped if m.get('Designator')=='C96']
    require(uid(rows)==uid(br) and len(uid(rows))==1 and uid(rows)[0], 'C96 图板对应异常')
    R=typed(rows,'RECT')
    T=typed(rows,'TEXT')
    outlines=[(k,i,box(v)) for k,i,v in R if not v.get('fillColor') or v.get('fillColor')=='none']
    top=[q for q in outlines if not any(t[0]!=q[0] and inside(q[2],t[2])for t in outlines)]
    inner=[q for q in outlines if q not in top]
    titles=[(k,i,v) for k,i,v in T if v.get('color')=='#000080' and v.get('fontSize')==20 and v.get('fontWeight') and not v.get('italic')]
    groups=[]
    for k,i,(l,t,r,b) in sorted(top,key=lambda q:(-q[2][1],q[2][0])):
        hit=[(line,h,v)for line,h,v in titles if l<v['x']<r and b<-v['y']<t]
        require(len(hit)==1, f'第{k}行主框题注数 {len(hit)}')
        line,h,v=hit[0]
        groups.append(dict(rectRow=k,titleRow=line,rectId=i,textId=h,box=[l,t,r,b],name=unescape(v['value']),
                           anchor=[v['x'],-v['y']],inset=[v['x']-l,t+v['y']],align=v.get('align')))
    require(len(titles)==len(groups)==len(set(g['titleRow']for g in groups)),'标题覆盖')
    gaps=Counter()
    for m in groups:
        l,t,r,b=m['box']
        for n in groups:
            x,y,u,z=n['box']
            if min(t,y)>max(b,z) and 0<=x-r<=30:gaps['横'+str(x-r)]+=1
            if min(r,u)>max(l,x) and 0<=b-y<=30:gaps['纵'+str(b-y)]+=1
    result=dict(doc=doc['uuid'],page=code,boardId=doc['board'],board=board,boardDoc=pcb['uuid'],
                version=doc['boardTitle'],C96=uid(rows)[0],rowRange=[doc['first'],doc['last']],sheet=paper(d,rows),
                rectangles=len(R),inner=inner,filled=[k for k,i,v in R if v.get('fillColor') not in (None,'none')],
                texts=len(T),headings=len(titles),notes=sum(v.get('fontSize')==15 and v.get('color')=='#990033' and bool(v.get('italic')) and bool(v.get('fontWeight'))for k,i,v in T),
                xInset=Counter(g['inset'][0]for g in groups),yInset=Counter(g['inset'][1]for g in groups),
                gapsWithin30=gaps,modules=groups)
    return result

def generate():
    d=load(20004)
    require(int(d['no'])==20004 and 'STM32G4' in d['name'] and 'FOC' in d['name'],'样板身份不正确')
    out=dict(no=d['no'],name=d['name'],uuid=d['uid'],sha256=d['sourceSHA'],coordinates='[left,top,right,bottom], API Y up',
             samples=[measure(d,'S01','B01'),measure(d,'S02','B05')])
    require([v['headings']for v in out['samples']]==[26,28],'换版后需复查')
    require(EX.resolve().is_relative_to(HOME),'工作区边界')
    EX.mkdir(exist_ok=True)
    with zipfile.ZipFile(rawpath(d)) as z:
        for obj in out['samples']:
            data=z.read('IMAGE/'+obj['doc']+'.webp')
            require(data[:4]==b'RIFF' and data[8:12]==b'WEBP','缺少原图预览')
            (EX/('20004_'+obj['page']+'.webp')).write_bytes(data)
    out['examples']={}
    for n in (20005,11):
        g=load(n)
        out['examples'][str(n)]=[dict(code=o['code'],title=o['title'],board=o['board'],page=o['uuid']) for o in g['docs'] if o['type']=='SCH_PAGE']
    for n,c in [(20004,'SYMBOL_103'),(20005,'SYMBOL_18')]:
        obj,rows=page(load(n),c)
        out[obj['title']]=[[k,box(o)]for k,i,o in typed(rows,'RECT')]
    out['catalog']=dict(Counter(item['state']for item in read(OUT/'目录.json')))
    (EX/'样板实测.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
    for g in out['samples']:
        print(g['version'],g['sheet']['title'],g['headings'],'主框',g['notes'],'小注',g['gapsWithin30'])
    return out
if __name__=='__main__':
    generate()
