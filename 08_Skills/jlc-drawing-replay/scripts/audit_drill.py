"""Inject reversible mistakes only in RAM, never edit source or retained layer files."""
from audit_scan import *
def exercises(n):return L7/'纠错演练'/f'{n:03}.json'
def inject(x,jobs,layers,lib,reports):
    exercises7=[]
    for (q,rr),clean in zip(jobs,reports,strict=True):
        c=q['code'];a,b,sc,rp,sp,pl,pt,rt,vi,me=[t.get(c)for t in layers]
        require(not any(u['state']=='FAIL'for u in clean['checks']),('基线冲突',c))
        changes=[]
        def change(check,row,target,key,new,desc):
            prev=target[key];require(prev!=new,check)
            changes.append((target,key,dict(check=check,line=row,wrong=new,correct=prev,action=desc)));target[key]=new
        try:
            if sc is not None:
                if a['wires']:
                    i,p=next(iter(a['wires'].items()));change('1-WIRE',p['line'],p,'line',-1,'把导线组归到不存在的原行')
                if sc['segments']:
                    s=sc['segments'][0];change('2-SEG',s[0],s,4,s[4]+5,'只移动导线终点 X')
                elif sc['components']:
                    s=sc['components'][0];change('2-PART',s['line'],s,'x',s['x']+5,'移动符号但不移动连接')
            else:
                if a['pads']:
                    p=next((p for p in a['pads']if p[2]),a['pads'][0]);change('1-PAD',p[3],p,2,p[2]+'_WRONG','抄错焊盘网络')
                if sp['figures']:
                    s=next((s for s in sp['figures'] if s.get('layerId')==11),sp['figures'][0]);change('3-SHAPE',s['line'],s,'layerId',12 if s['layerId']==11 else 11,'混淆板框与其他层')
                elif sp['layers']:
                    z=sp['layers'][0];change('3-LAYER',z[0],z,3,not z[3],'反转层启用标记')
                if pt['objects']:
                    o=next(iter(pt['objects'].values()));change('4-POSE',o['line'],o,'angle',((o['angle']or 0)+180)%360,'同一原点误转半圈')
                via=next((p for net in rt['nets'].values()for p in net['vias']),None)
                track=next((p for net in rt['nets'].values()for p in net['tracks']),None)
                if via:change('5-VIA',via[0],via,2,via[2]+1,'过孔中心 X 偏移 1 mil')
                if track:change('5-TRACK',track[0],track,2,2 if track[2]==1 else 1,'把铜线归到另一层')
            if vi['labels']:
                p=next((p for p in vi['labels']if p['role']=='位号'),vi['labels'][0]);change('6-TEXT',p['line'],p,'show',not p['show'],'颠倒文字显示状态')
            if not changes:continue
            failed=examine7(q,rr,layers,lib)
            found={r['check']:r['rows'] for r in failed['checks']if r['state']=='FAIL'}
            expected={j['check']:[j['line']]for t,k,j in changes}
            if '1-WIRE' in expected:expected['1-WIRE'].append(-1)
            if '6-COUNT'in found and '6-TEXT'in expected:expected['6-COUNT']=[q['first']]
            require(found==expected,(c,found))
        finally:
            for target,key,j in reversed(changes):target[key]=j['correct']
        after=examine7(q,rr,layers,lib)
        require(after==clean,('恢复未通过',c))
        exercises7.append(dict(code=c,uuid=q['uuid'],tests=[j for t,k,j in changes],detected=found,retest='MATCH_BASELINE'))
    write(exercises(x['no']),dict(**sub(x,'no uid sourceSHA'),docs=exercises7))
def rehearse(n):return audit(n,inject)
if __name__=='__main__':
    exercises(0).parent.mkdir(exist_ok=True,parents=True)
    result7(0).parent.mkdir(exist_ok=True,parents=True)
    cat=read(OUT/'目录.json');ids=list(map(int,sys.argv[1:]))or [a['no'] for a in cat if a['state']!='MISSING']
    with concurrent.futures.ProcessPoolExecutor(3)as pool:rs=list(pool.map(run3,itertools.repeat(rehearse),ids))
    errors=[a['no']for a in rs if a['state']!='READ']
    total=sum((Counter(a['stats']) for a in rs if a['state']=='READ'),Counter())
    print(total,'errors',errors)
    require(not errors,'读取失败')
    if not sys.argv[1:]:write(L7/'重读清单.json',dict(time=dt.datetime.now().astimezone().isoformat(),entries=rs+[sub(a,'no state uid')for a in cat if a['state']=='MISSING'],stats=total))
    if total['FAIL']:sys.exit(2)
