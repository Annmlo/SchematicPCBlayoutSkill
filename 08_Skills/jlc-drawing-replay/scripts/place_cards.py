from place import *
from compose_cards import md,js,brief
from urllib.parse import quote
HERE=Path(__file__).resolve().parent
def save4(path_,s):
    require(path_.resolve().is_relative_to(L4.resolve()),path_)
    path_.parent.mkdir(parents=True,exist_ok=True)
    t=path_.with_suffix('.part');t.write_text(s,'utf8');t.replace(path_)
def classify(c):
    diffs=[r[4]-r[3]for r in c['pairs']]
    if min(diffs)>.01:return '原向两端短'
    if max(diffs)<-.01:return '旋转后两端短'
    if min(diffs)<-.01 and max(diffs)>.01:return '一增一减'
    return '近似持平项'
def screen(b,a,c):
    peer=b['objects'][c['peer']]
    if not(b['outline']=='EXACT_JOIN' and not b['panel'] and a['inside'] and peer['inside'] and a.get('peerCount')==1 and len(c['pairs'])==2):return False
    return all(sum(t['net']==p['net'] for t in peer['pads'])==1 and not p['special'] and not p['through'] for p in a['pads'])
def case(n,b,a,c):
    v=b['objects'][c['peer']]
    return [n,b['code'],a['ref'],a['kind'],a['id'],a['angle']or 0,v['ref'],c['faces'],classify(c),screen(b,a,c),
      [[u,net,w,d,e,pin(a,u)['at'],pin(v,w)['at'],k]for u,net,w,d,e,k in c['pairs']],[a['x'],a['y']]]
def describe(b,a,c):
    target=md(b['objects'][c['peer']]['ref'])
    return '、'.join(f"脚 {md(u)} 到 {target}.{md(w)}（{md(net)}）{d:g} → {e:g}"for u,net,w,d,e,k in c['pairs'])
def run():
    idx=defaultdict(list);examples=defaultdict(list);stats=defaultdict(Counter);modes=Counter();samples=[];byKind=defaultdict(Counter);menu=[];ids=set()
    for d in read(OUT/'目录.json'):
        n=d['no'];g=d['group'];code=f'{n:03}'
        if d['state']=='MISSING':idx[g].append(f'- {code} 缺包 UNKNOWN');continue
        src=load(n);v=read(data(n));require(src['sourceSHA']==v['sourceSHA'],'版本')
        rel=f'逐工程/{g}/{code}.md';url=quote(rel,safe='/');st=v['stats']
        card=[f"# {code}　{md(v['name'])}",f"工程 `{v['uid']}`　摘要 `{v['sourceSHA']}`",
        f"[目录](../../第四层目录.md) · [朝向对照](../../朝向对照.html#{n}) · [证据](../../逐件证据/{code}.json) · [机械投影](../../../第三层_PCB空间规划/空间对照.html#{n})",
        '统一顶视，原生 mil。下表的距离依次是原朝向和绕实例锚点转 180° 的二维焊盘中心距。对端按同网候选选择，须查脚号和电路角色。未给出距离的器件仍要核实机械约束和引脚。']
        if not v['boards']:card.append('无 PCB 文档。')
        for b in v['boards']:
            stats[g].update(b['stats']);objs=b['objects']
            card.append(f"## {b['code']}　{md(b['boardTitle'])}　{b['outline']}\n\n板组 `{b['board'] or 'UNKNOWN'}`　文档 `{b['uuid']}`。")
            if not objs:card.append('无器件。');continue
            tbl=['|位号与原行|角色与面别|X / Y / 角度|已定位脚|原向 → 半圈，或下一步|','|---|---|---|---|---|']
            for a in sorted(objs.values(),key=lambda a:(a['role'],a['line'])):
                t=a['comparisons']
                tip={'锁定':'保持原位，查锁定原因和邻件','机械与可达':'先查开孔、方向、插拔与工具空间','时钟候选':'分清两振荡脚与负载支路','另查':'确认型号、单元与机械边界','主件候选':'按脚号分扇区，列电源与返回端','支路候选':'逐脚查同网端，勿套公共网'}[a['role']]
                if t:
                    c=t[0]
                    tip=describe(b,a,c)
                    if len(c['pairs'])==2:
                        rec=case(n,b,a,c);samples.append(rec);modes[rec[8]]+=1
                        if rec[9]:
                            stats[g][rec[8]]+=1;stats[g]['screen']+=1;ids.add(n);byKind[a['kind']][rec[8]]+=1
                        tip+=f"。{rec[8]}，候选主件 {a['peerCount']} 个"
                        examples[g].append((not rec[9],rec[8]!='一增一减',n,b['code'],a['ref'],tip,url))
                    else:tip='单端分别看。'+'。'.join(describe(b,a,x)for x in t)
                if a['inside'] is not True:tip+='。板内位置待核'
                if a['unresolved']:tip+='。另有脚映射未定'
                tbl.append(f"|{md(a['ref']or a['id'])} · {a['line']}|{a['role']} · {a['layerId']}|{a['x']} / {a['y']} / {a.get('angle')}|{len(a['pads'])}|{tip}|")
            card.append('\n'.join(tbl))
        save4(L4/rel,'\n\n'.join(card)+'\n')
        idx[g].append(f"- [{code} {md(v['name'])}]({url})　板 {len(v['boards'])}，位号 {st.get('refs',0)}，定位焊盘 {st.get('located',0)}。")
    total=sum(stats.values(),Counter())
    index=['# 第四层　逐件摆放证据','[操作手册](../../../08_Skills/jlc-drawing-replay/references/第四层器件摆放决策.md) · [朝向对照](朝向对照.html) · [22 类练习](分类练习.md) · [核验与边界](核验与边界.md)']
    qa=['# 22 类摆放练习','每类抽一件。先用 part 查两端、面别和候选数量，遮住距离列做判断，再到[对照图](朝向对照.html)复核。分别解释哪端靠近、哪端远离、哪些连接或结构证据仍未知。若只有几何候选，不能声称是专属配对。','|类别|带位号实例|双网候选|收窄样本|一增一减|','|---|---|---|---|---|']
    items=[]
    for group,ls in idx.items():
        index.extend(['## '+md(group),*ls]);a=stats[group]
        qa.append(f"|{md(group)}|{a['refs']}|{a['twoSides']}|{a['screen']}|{a['一增一减']}|")
        if not examples[group]:continue
        weak,_,n,k,ref,tip,url=min(examples[group])
        items.append(f"## {md(group)}　[{n:03} {k} {md(ref)}]({url})\n\n{tip}。"+('未进入收窄样本，先解释排除条件。'if weak else '进入收窄样本，仍需查功能与机械。'))
    save4(L4/'分类练习.md','\n'.join(qa)+'\n\n'+'\n\n'.join(items))
    save4(L4/'第四层目录.md','\n\n'.join(index))
    write(L4/'汇总.json',dict(stats=total,groups=stats,allComparisons=modes,selectedKinds=byKind,selectedProjects=len(ids)))
    write(L4/'对照索引.json',samples)
    print(total,modes,len(ids),len(items))
def render():
    save4(L4/'朝向对照.html',(HERE/'place_view.html').read_text('utf-8-sig').replace('/*data*/[]',js(read(L4/'对照索引.json'))))
if __name__=='__main__':
    if '--html'not in sys.argv:run()
    if (HERE/'place_view.html').exists():render()
