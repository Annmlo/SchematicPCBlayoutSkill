"""核相向的两根单排针与逐行端点。输入为独立预期表、实际针脚和网表。"""
import argparse,csv,sys
from math import isclose

def same(a,b):
    return isclose(a,b,rel_tol=0,abs_tol=1e-7)
from sheet_plan import local,read,require

def scan(snapshot,coords,ref1,ref2):
    parts={a['designator']:a for a in snapshot['c']if a['componentType']=='part'}
    require(ref1!=ref2,'左右排针重复')
    rows=[]
    for ref,sign in [(ref1,1),(ref2,-1)]:
        item=parts[ref];loc=coords[ref];actual=snapshot['net']['components'][item['uniqueId']]
        require(item['primitiveId']==loc['id'] and actual['props']['Designator']==ref,ref+' 实物 ID 或位号不符')
        pp=loc['pins'];nums=[v[0]for v in pp]
        require(len(pp)>=2 and len(set(nums))==len(pp) and set(nums)==set(actual['pinInfoMap']) and '1'in nums,ref+' 脚号缺失、重复或端点数不符')
        require(all(same(z[1],pp[0][1])for z in pp) and len({z[2]for z in pp})==len(pp),ref+' 未形成独立竖列')
        ordered=sorted(pp,key=lambda v:-v[2])
        require(ordered[-1 if sign==1 else 0][0]=='1',ref+' 第 1 脚位置不对')
        require(all(same(u[2]-v[2],ordered[0][2]-ordered[1][2]) for u,v in zip(ordered,ordered[1:])),ref+' 针距不等')
        for number,x,y,pid in ordered:
            require(pid.startswith(loc['id']+'-') and (x-item['x'])*sign>0,ref+'.'+number+' 脚 ID 或朝向异常')
            connected=[]
            for w in snapshot['w']:
                t=w['line']
                require(len(t)%4==0,'该版本坐标需先按实际线段结构展开')
                for a,b,u,v in zip(t[0::4],t[1::4],t[2::4],t[3::4]):
                    if same(y,b) and same(y,v) and (same(a,x) or same(u,x)) and (u+a-2*x)*sign>1e-7:
                        connected.append((a+u-x,w['net']))
            require(len(connected)==1,f'{ref}.{number} 引出线未唯一向内连接')
            end,label=connected[0]
            net=actual['pinInfoMap'][number]['net']
            require(net and (not label or label==net),ref+'.'+number+' 信号未接或线名和网表不一致')
            rows.append(dict(ref=ref,pin=number,x=x,y=y,end=end,net=net))
    left,right=([r for r in rows if r['ref']==k]for k in [ref1,ref2])
    require(len(left)==len(right) and all(same(i['y'],j['y']) for i,j in zip(left,right)),'两列针脚没有逐行对齐')
    require(all(i['end']<j['end'] for i,j in zip(left,right)),'两排水平线接触或相交')
    return rows

def clearance(snapshot,rows,ground,dy,half):
    require(half>0 and dy>0,'地符号实际尺寸无效')
    gaps=[]
    for r in rows:
        if r['net']!=ground:continue
        ref=r['ref']+'.'+r['pin']
        sym=[o for o in snapshot['c']if o['componentType']=='netflag' and o.get('net')==ground and same(o['x'],r['end']) and same(o['y'],r['y'])]
        require(len(sym)==1 and sym[0]['rotation']==0,ref+' 需要实测垂直地符号')
        x=r['end']
        for a in rows:
            if not same(a['y'],r['y']-dy) or a['net']==ground:continue
            low,high=sorted([a['x'],a['end']])
            g=max(low-(x+half),x-half-high)
            require(g>1e-7,f"{ref} 地横杠触碰 {a['ref']}.{a['pin']}")
            gaps.append(g)
    require(gaps,'无适用的地横杠与相邻行，请按真实符号另查')
    return min(gaps)

def mapping(snapshot,rows,chip,table):
    chips=[z for z in snapshot['net']['components'].values()if z['props']['Designator']==chip]
    require(len(chips)==1,'MCU 位号不唯一')
    pp=chips[0]['pinInfoMap']
    ends={(r['ref'],r['pin']):r['net']for r in rows}
    used=set();seen=set()
    for a in table:
        k=a['mcuPin'];point=(a['ref'],a['pin'])
        require(k not in seen and point not in used,'重复针脚 '+str(point))
        require(a['net'] and a['net']==pp[k]['net']==ends[point],chip+'.'+k+' 与 '+'.'.join(point)+' 对应错误')
        seen.add(k);used.add(point)
    require(seen==set(pp) and used==set(ends),'全物理脚模式要求两边清单完整')
    return len(used)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for f in ('snapshot','left','right'):ap.add_argument(f)
    ap.add_argument('--coords',help='仅限旧快照，使用 v 字段提供匹配的引脚表')
    ap.add_argument('--all-pins',nargs=2,metavar=('MCU','CSV'))
    ap.add_argument('--ground',nargs=3,metavar=('NET','DOWN','HALF_WIDTH'))
    o=ap.parse_args();s=read(o.snapshot)
    loc=read(o.coords)['v'] if o.coords else s['pinLocations']
    rows=scan(s,loc,o.left,o.right)
    if o.all_pins:
        u,t=o.all_pins
        with local(t).open('r',encoding='utf-8-sig',newline='') as f:print('全脚对应',mapping(s,rows,u,csv.DictReader(f)))
    if o.ground:
        n,d,h=o.ground
        print('最小横杠至异网线段净空',clearance(s,rows,n,float(d),float(h)))
    print('HEADER_ROWS_ONLY',len(rows)//2,'行。未选的检查、同网脚间物理区分及文字需另核。')
if __name__=='__main__':
    try:main()
    except (KeyError,TypeError,ValueError,IndexError,AttributeError,OSError) as e:sys.exit('未通过 '+str(e))
