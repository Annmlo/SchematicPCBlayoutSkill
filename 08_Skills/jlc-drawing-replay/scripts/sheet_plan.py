"""离线拟定分区，核对原生矩形和题注。不向 EDA 写入，不代表电气或视觉验收。"""
import argparse, json, math, sys
from pathlib import Path
from html import escape
from collections import Counter
from itertools import combinations

ROOT=Path(__file__).resolve().parents[3]
EX=ROOT/'10_设计范例/统一原理图画法'
FC=ROOT/'10_设计范例/STM32F103C8T6_在线单页'
SHEETS={'A4':([1170,825],[458,190,1160,10]),'A3':([1655,1170],[943,190,1645,10]),
        'C':([2200,1700],[1488,190,2190,10])}

def require(condition,message):
    if not condition:
        raise ValueError(message)

def local(v):
    f=Path(v).resolve()
    require(f.is_relative_to(ROOT) and f!=ROOT,'路径须在本工作区内')
    return f

def read(f):
    def unique(pairs):
        d={}
        for k,v in pairs:
            require(k not in d,'重复 JSON 键 '+k)
            d[k]=v
        return d
    return json.loads(local(f).read_text(encoding='utf-8-sig'),object_pairs_hook=unique)

def dump(o):
    return json.dumps(o,indent=2,ensure_ascii=False,allow_nan=False)

def inside(a,b):
    return a[0]>=b[0] and a[1]<=b[1] and a[2]<=b[2] and a[3]>=b[3]

def valid(b):
    return isinstance(b,list) and len(b)==4 and all(type(v) in (int,float) and math.isfinite(v) for v in b) and b[0]<b[2] and b[3]<b[1]

def gap(a,b):
    return max(a[0]-b[2],b[0]-a[2],a[3]-b[1],b[3]-a[1])

def dim(b):
    return b[2]-b[0],b[1]-b[3]

def header(mid,title,box):
    l,t,r,b=box
    return dict(id=mid,title=title,box=box,anchor=[l+15,t-30])

def sheet(fmt,board='demo',minimum=True):
    size,stamp=SHEETS[fmt]
    return dict(schema=1,board=board,kind='minimum' if minimum else 'system',format=fmt,
                size=size,stamp=stamp,gap=10,margin=20,pages=[])

def f103():
    out=sheet('A3','F103_演示')
    blocks=[
        ('in','Type-C 供电',[20,1150,345,850]),
        ('reg','5V 转 3.3V',[355,1150,800,850]),
        ('reset','复位',[810,1150,1140,850]),
        ('boot','启动模式',[1150,1150,1635,850]),
        ('dec','主控去耦',[20,840,460,540]),
        ('swd','SWD 下载',[20,530,460,245]),
        ('mcu','STM32F103C8T6',[470,840,1110,245]),
        ('io','扩展排针',[1120,840,1635,245]),
        ('xtal','高速与低速晶振',[20,235,925,20])]
    out['pages']=[dict(id='P1',title='STM32F103C8T6 最小系统',modules=[header(*b)for b in blocks])]
    out['core']=[b[0]for b in blocks]
    out['inventory']=out['core'].copy()
    return out

def validate(p):
    require(p.get('schema')==1 and p.get('format','').strip() and p.get('board','').strip(),'缺少板组或版本')
    require(p['kind'] in ('minimum','system'),'kind 非法')
    if p['format'] in SHEETS:
        require(p['size']==SHEETS[p['format']][0],'纸张与库中示例尺寸不符。按实测填写自定义 format，勿混用纸幅')
    w,h=p['size']
    g,m=p['gap'],p['margin']
    require(all(type(i) in (int,float) and math.isfinite(i) and i>0 for i in [g,m,w,h]),'图幅、边距或沟宽异常')
    require(g>=5 and m>=g,'此模板沟宽须至少 5，页边距须覆盖沟宽')
    safe=[m,h-m,w-m,m]
    require(valid(safe) and valid(p['stamp']) and inside(p['stamp'],[0,h,w,0]),'图幅或图签坐标')
    pages=p['pages']
    require(pages and (len(pages)==1 or p['kind']!='minimum'),'最小系统必须一页，页集不能为空')
    mids={};pids=set()
    for pg in pages:
        name=pg['id']
        require(name.strip() and name not in pids and pg['title'].strip(), '页号、页名缺失或重复')
        pids.add(name)
        require(pg['modules'],f'{name} 空页')
        for mod in pg['modules']:
            k=mod['id']; box=mod['box']
            require(k.strip() and k not in mids, '重复或空模块 ID '+k)
            mids[k]=name
            require(valid(box) and inside(box,safe),f'{name}/{k} 越界或矩形方向错误')
            require(gap(box,p['stamp'])>=g, f'{name}/{k} 侵入图签或净空不足')
            a,b=mod['anchor'];l,t,r,f=box
            require(5<=a-l<=30 and 20<=t-b<=40 and f+20<b and a<r-5,f'{k} 主标题未在左上预留带')
            title=mod['title']
            require(title.strip() and '\n' not in title and title==title.strip(),f'{k} 空题名、首尾空格或换行')
            est=sum(20 if ord(c)>127 else 12 for c in title)
            require(a+est<=r-5, f'{k} 标题估宽 {est} 超过可用宽度，先加宽或用短题名')
            for q in mod.get('bounds',[]):
                require(valid(q) and inside(q,[l+5,b-10,r-5,f+5]),f'{k} 内容越界或压标题带 {q}')
        for u,v in combinations(pg['modules'],2):
            require(gap(u['box'],v['box'])>=g,f"{name} {u['id']} 与 {v['id']} 重叠或间距不足")
    core=p.get('core',[])
    if p['kind']=='minimum':
        require(set(core)==set(mids),'最小系统功能清单与分区不符')
    require(len(core)==len(set(core)) and set(core)<=set(mids) and len({mids[q]for q in core})<=1,'主控最小系统缺模块或被拆页')
    if 'inventory' in p:
        require(len(p['inventory'])==len(mids) and set(p['inventory'])==set(mids),'漏排或擅增了模块')
    keys=set()
    for link in p.get('links',[]):
        u,v=link['from'],link['to']
        require(u in mids and v in mids and mids[u]!=mids[v], '跨页表端点或页号异常')
        require(all(link.get(q,'').strip() for q in ('net','scope','sourcePin','targetPin','direction')), '跨页记录缺字段')
        key=(link['net'],link['scope'],u,v,link['sourcePin'],link['targetPin'])
        require(key not in keys,'跨页记录重复')
        keys.add(key)
    if len(pages)>1:
        require('links' in p and (p['links'] or p.get('independentReason','').strip()),'多页需提供逐条跨页表或独立页依据')
        used={mids[x[k]] for x in p['links'] for k in ('from','to')}
        require(used==pids or p.get('independentReason','').strip(),'有页既没有跨页记录也没有独立依据')
    return len(mids)

def pack(spec):
    """按已选页与行自上向下排版，不自动切开模块，不缩放内容。"""
    p={k:v for k,v in spec.items() if k!='pages'}
    p['pages']=[]
    m=p['margin'];g=p['gap'];w,h=p['size']
    for rowpage in spec['pages']:
        pg=dict(id=rowpage['id'],title=rowpage['title'],modules=[])
        y=h-m
        for row in rowpage['rows']:
            require(row and all(len(i)==4 and type(i[2])==int and type(i[3])==int and i[2]>0 and i[3]>0 for i in row),'每行须填 [ID,标题,净宽,净高]')
            hh=max(i[3]for i in row)+55
            right=w-m
            if y-hh<p['stamp'][1]+g:
                right=min(right,p['stamp'][0]-g)
            need=sum(i[2]+20 for i in row)+(len(row)-1)*g
            require(y-hh>=m and need<=right-m,f"{pg['id']}/{row[0][0]} 需宽 {need} 高 {hh}，剩宽 {right-m} 高 {y-m}。换行、移完整列或扩大图幅")
            x=m
            for k,name,cw,ch in row:
                end=x+cw+20
                item=header(k,name,[x,y,end,y-hh])
                item['bounds']=[[x+10,y-45,x+10+cw,y-45-ch]]
                pg['modules'].append(item)
                x=end+g
            y-=hh+g
        p['pages'].append(pg)
    validate(p)
    return p

def native(p,pg,s):
    """按原生 API 回读，计划框一对一，装饰图元必须列明。"""
    validate(p)
    page,=[o for o in p['pages'] if o['id']==pg]
    require(p.get('projectId') and page.get('uuid') and s.get('doc',{}).get('documentType')==1,'缺少真实工程或原理图 ID')
    require(s['doc']['parentProjectUuid']==p['projectId'] and s['doc']['uuid']==page['uuid'],'工程或页 ID 不符')
    rs=s['rect'];ts=s['texts']
    by_id={o['primitiveId']:o for o in rs+ts}
    require(len(by_id)==len(rs)+len(ts),'图元 ID 重复')
    remaining=set(by_id)
    for m in page['modules']:
        l,t,r,b=m['box']
        rect=[o for o in rs if [o['topLeftX'],o['topLeftY'],o['width'],o['height']]==[l,t,r-l,t-b]]
        require(len(rect)==1,m['id']+' 框丢失、重复、移位或尺寸错误')
        q=rect[0]
        require(q.get('rotation')==0 and q.get('cornerRadius')==0 and str(q.get('color')).lower()=='#000000' and q.get('fillColor') in (None,'none'),m['id']+' 请核黑色直角无填充框')
        remaining.remove(q['primitiveId'])
        title=[o for o in ts if [o['x'],o['y']]==m['anchor'] and o['content']==m['title']]
        require(len(title)==1,m['id']+' 标题内容或坐标不一致')
        v=title[0]
        require(str(v['textColor']).lower()=='#000080' and v['bold'] is True and v['italic'] is False and not v['underLine'] and v['rotation']==0 and v['fontSize']==20 and v['alignMode']==3,m['id']+' 标题样式不符')
        remaining.remove(v['primitiveId'])
    extra=page.get('otherPrimitives',{})
    require(set(extra)==remaining and all(reason.strip() for reason in extra.values()),'有未解释的框或文字，核对图例和注释 ID '+str(sorted(remaining^set(extra))[:8]))
    return len(page['modules'])

def preview(p):
    w,h=p['size'];gap=60
    height=(h+gap)*len(p['pages'])
    items=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {height}" width="{w}" height="{height}" font-family="Microsoft YaHei, sans-serif">']
    for i,pg in enumerate(p['pages']):
        offset=i*(h+gap)
        items+= [f'<g transform="translate(0 {offset})"><rect width="{w}" height="{h}" fill="white" stroke="#333"/>']
        def rect(b,style):
            l,t,r,f=b
            return f'<rect x="{l}" y="{h-t}" width="{r-l}" height="{t-f}" {style}/>'
        items+= [rect(p['stamp'],'fill="#f0f3f8" stroke="#607083"'),f'<text x="{p["stamp"][0]+12}" y="{h-p["stamp"][1]+35}" font-size="18">图签预留 · {escape(pg["title"])}</text>']
        for m in pg['modules']:
            x,y=m['anchor']
            items += [rect(m['box'],'stroke="black" fill="none"'),f'<text font-size="20" fill="#000080" font-weight="bold" x="{x}" y="{h-y}">{escape(m["title"])}</text>']
            for b in m.get('bounds',[]):items.append(rect(b,'fill="#eef4fa" stroke="#8ca3b4" stroke-dasharray="5 5"'))
        items.append(f'<text x="20" y="{h+34}" font-size="17" fill="#374151">{escape(pg["id"])} · 分区试排 · 不含电路</text></g>')
    return ''.join(items)+'</svg>'

def output(folder,p):
    n=validate(p)
    d=local(folder)
    d.mkdir(parents=True,exist_ok=True)
    dest=[local(d/q)for q in ('分区.json','分区.svg')]
    require(not any(q.exists() for q in dest),'同名成果已存在，换空目录')
    for f,c in zip(dest,[dump(p),preview(p)]):
        with f.open('x',encoding='utf8') as stream:stream.write(c)
    print('PLAN_ONLY',len(p['pages']),'页',n,'模块',d)

def run():
    a=argparse.ArgumentParser(description=__doc__)
    sub=a.add_subparsers(dest='cmd',required=True)
    sub.add_parser('demo').add_argument('out')
    for cmd in ('check','pack','native','preview'):
        c=sub.add_parser(cmd); c.add_argument('file')
        if cmd in ('pack','preview'):c.add_argument('out')
        if cmd=='native':c.add_argument('page');c.add_argument('readback')
    v=a.parse_args()
    if v.cmd=='demo':return output(v.out,f103())
    p=read(v.file)
    if v.cmd=='pack':return output(v.out,pack(p))
    if v.cmd=='preview':return output(v.out,p)
    if v.cmd=='check':
        n=validate(p)
        counts=[len(m.get('bounds',[])) for pg in p['pages'] for m in pg['modules']]
        print('PLAN_ONLY',n,'模块，内容外界',sum(counts),'组，未给外界的模块',counts.count(0),'个。未核实实际字形、工程、网表。')
    if v.cmd=='native':print('FRAMES_ONLY',native(p,v.page,read(v.readback)),'框题对。仍须核实真实渲染、连接与同步。')

if __name__=='__main__':
    try:run()
    except (ValueError,KeyError,IndexError,AttributeError,TypeError,OSError) as e:
        sys.exit('未通过，检查输入和本项证据 '+str(e))
