"""统计已归档页的构图差异，选局部样板时使用。只读冻结项目，不做风格投票。"""
from collections import Counter,defaultdict
from pathlib import Path
import json,csv,zipfile
from model import OUT,read,rawpath,entry,split,key
from replay import load
from sheet_plan import EX,require,dump,local

def summarize():
    cat=read(OUT/'目录.json')
    summary=Counter();group_sizes=Counter()
    pages=[];skipped=[];styles=Counter()
    for item in cat:
        n=item['no']
        if item['state']=='MISSING':
            skipped.append([n,item['state']])
            continue
        d=load(n)
        require(d['uid']==item['uid'],'项目身份变化')
        docs={o['uuid']:o for o in d['docs'] if o['type']=='SCH_PAGE'}
        groups=Counter((o.get('board'),o.get('schematic'))for o in docs.values())
        summary['读取工程包']+=1
        if not docs:continue
        summary['有原理图的包']+=1
        summary['多个原理图或板组的包']+=int(len(groups)>1)
        group_sizes.update(groups.values())
        counts=defaultdict(dict)
        with zipfile.ZipFile(rawpath(d))as z,z.open(entry(z)) as f:
            active=None
            for k,line in enumerate(f,1):
                if b'"DOCHEAD"' in line[:140]:
                    h,v=split(line)
                    if h['type']=='DOCHEAD':active=json.loads(v)['uuid']
                if active not in docs or not (b'"RECT"' in line[:120] or b'"TEXT"' in line[:120]):continue
                h,v=split(line)
                if h['type'] not in ('TEXT','RECT'):continue
                identity=key(h,k)
                if v:counts[active][identity]=json.loads(v)
                else:counts[active].pop(identity,None)
        for uid,o in docs.items():
            R=[v for (t,_),v in counts[uid].items() if t=='RECT']
            T=[v for (t,_),v in counts[uid].items() if t=='TEXT']
            require([len(R),len(T)]==[o['active'].get('RECT',0),o['active'].get('TEXT',0)],f"{n} {o['code']} 图元数量变化")
            cols=Counter(v.get('strokeColor') or '默认' for v in R)
            hs=Counter((v.get('color'),v.get('fontSize'),v.get('fontWeight'),v.get('italic'))for v in T)
            styles.update(hs.keys())
            summary['页']+=1
            summary['有独立矩形的页']+=bool(R)
            summary['无独立矩形的页']+=not R
            summary['有独立文字的页']+=bool(T)
            summary['有明确绿色矩形的页']+=bool(cols['#00FF00'])
            summary['出现深蓝20粗正体的页']+=bool(hs[('#000080',20,True,False)])
            pages.append([n,item['state'],o['code'],o.get('board'),o.get('schematic'),o['uuid'],
                        groups[o.get('board'),o.get('schematic')],len(R),len(T),hs['#000080',20,True,False],
                        ', '.join(f'{k} × {v}'for k,v in cols.most_common(4))])
    require(summary['读取工程包']+len(skipped)==len(cat) and summary['页']==len(pages)>0,'统计不全')
    metadata=dict(目录=len(cat),统计=summary,有档案无可用位号或图板=[[a['no'],a['state']]for a in cat if a['state'] in ('NO-REF','NO-DOC')],
        缺包=skipped,同板组同原理图的页数分布={str(k):v for k,v in sorted(group_sizes.items())},
        独立文字属性组合数=len(styles),说明='只计页上的活动 RECT 与 TEXT，不含库图形。样式组合按颜色、字号、粗体和斜体原字段计，缺省值不等同渲染结果。矩形数不代表功能数。')
    local(EX/'训练集风格覆盖.json').write_text(dump(metadata),'utf8')
    with local(EX/'逐页风格索引.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f);w.writerow(['工程号','状态','页代码','板组','原理图','页ID','同组同图页数','RECT','TEXT','深蓝20粗正体','框描边字段示例']);w.writerows(pages)
    print(dump(metadata))
if __name__=='__main__':summarize()
