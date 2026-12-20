"""保守检查简单板框外接矩形以外的顶层丝印。只报告明确越界，不判定完整合规。"""
from model import active,selected,num
def screen(z,d,q,rows,steps,ids):
    check=dict(state='UNKNOWN',unit='mil',scope='原板未旋转矩形外界、顶面未旋转封装、局部顶丝印直线。未核板角、挖槽、器件外形、文字、禁布和工艺净距。',results=[])
    boxes=[v.get('path') for (t,i),(k,h,v) in rows.items() if t=='POLY' and isinstance(v,dict) and v.get('polyType')=='BOARD_OUTLINE']
    if len(boxes)!=1:return check
    box=boxes[0]
    if not isinstance(box,list) or len(box)<6 or box[0]!='R' or box[5]!=0 or not all(num(a) for a in box[1:5]):return check
    x0,y1,w,h=box[1:5]
    if w<=0 or h<=0:return check
    x1=x0+w;y0=y1-h
    check['bounds']=[x0,y0,x1,y1]
    by_uid={v['uuid']:v for v in d['docs'] if v['uuid']}
    memo={}
    def library(uid,kind):
        if not uid or uid not in by_uid or by_uid[uid]['type']!=kind:return {}
        if uid not in memo:memo[uid]=active(selected(z,by_uid[uid]))
        return memo[uid]
    for step in steps:
        row=ids[step['id']]
        ref=row[0]
        x,y=step['target']
        report=dict(ref=ref,state='UNKNOWN')
        check['results'].append(report)
        if row[5]!=1 or row[4]!=0 or row[6]:continue
        uid=row[9]
        if not uid:
            dev=library(row[8],'DEVICE')
            uid=next(((v.get('attributes') or {}).get('Footprint') for (t,i),(k,head,v) in dev.items() if t=='META'),None)
        tests=[]
        for (t,i),(k,head,v) in library(uid,'FOOTPRINT').items():
            if t!='POLY' or v.get('layerId')!=3:continue
            line=v.get('path');width=v.get('width')
            if (not isinstance(line,list) or len(line)!=5 or line[2]!='L' or not num(width) or
                    not all(num(a) for a in line[:2]+line[3:])):continue
            for dx,dy in (line[:2],line[3:]):
                overshoot=max(x0-x-dx,x+dx-x1,y0-y-dy,y+dy-y1)
                tests.append((overshoot,k,width))
        if tests:
            amount,k,width=max(tests)
            report.update(footprint=uid,record=k,strokeWidth=width,centerOverrun=round(max(0,amount),7),
                          sampledEndpoints=len(tests),state='OUTSIDE' if amount>1e-6 else 'PARTIAL')
    if any(r['state']=='OUTSIDE' for r in check['results']):check['state']='OUTSIDE'
    elif all(r['state']=='PARTIAL' for r in check['results']):check['state']='PARTIAL'
    return check
