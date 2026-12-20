from audit import *
from compose_cards import md,js,quote
def save(p,t):
    require(p.resolve().is_relative_to(L7.resolve()),p)
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.part');tmp.write_text(t,encoding='utf8');tmp.replace(p)
def build():
    log=read(L7/'重读清单.json');cat=read(OUT/'目录.json');idx={v['no']:v for v in log['entries']}
    require(len(idx)==len(cat)==len(log['entries']) and not log['stats'].get('FAIL'),'覆盖或冲突')
    summary=Counter();groups=defaultdict(list);quiz=[];counts=Counter();ds=Counter();modes=Counter();status=Counter()
    todo=['# 缺证与回查入口','10001、10008 缺包。079 没有图板文档。016、161 缺位号，不能借同名器件补齐。','表中列出需要进一步确认的证据。CONFLICT 表示网名证据冲突，须查别名、局部作用域、脚号和版本。OPEN、ARC_CHECK 等是轮廓重建状态。各列可能重叠，勿相加为缺陷数。','板 | 轮廓 | 4-PIN | 待定位 | 网名冲突 | 明细\n---|---|---|---|---|---']
    directory=['# 第七层 · 全库自检和纠错','[错录练习](纠错练习.html) · [实操](六组实操.md) · [待查](待查目录.md) · [核验范围](核验与边界.md)','缺 10001、10008。通过项仅指档案指定字段。查实体风险时读每张板的证据状态。']
    qa=['# 22 类自检练习','先按行号回读，再对照错录、定位受影响层次，最后复核整包。网页可按工程或层筛选。']
    for it in cat:
        n=it['no'];tag=f'{n:03}';g=it['group'];state=it['state']
        if state=='MISSING':
            require(idx[n]['state']=='MISSING','缺包');continue
        v=read(result7(n));ex=read(exercises(n));a=read(graph(n));b=read(data(n))
        require(all(x['sourceSHA']==it['sourceSHA']for x in (v,ex,a,b,idx[n]))and v['stats']==idx[n]['stats'],'版本')
        summary.update(v['stats']);summary['原始行']+=v['records'];summary['已读工程']+=1
        link='逐工程/'+g+'/'+tag+'.md';risk='待查/'+tag+'.json';details=[]
        card=['# '+tag+'　'+md(v['name']),f"工程 `{v['uid']}`　SHA256 `{v['sourceSHA']}`",f"[目录](../../第七层目录.md) · [逐项结果](../../逐项核验/{tag}.json) · [错录与恢复](../../纠错演练/{tag}.json) · [待查端点](../../{risk})",'归档事实一致不代表实物合格。行号属于本版。文档内同时改动不同字段，在内存恢复后逐项与基线比较。']
        if not v['docs']:card.append('UNKNOWN　未发现有效图板文档。')
        if state=='NO-REF':card.append('UNKNOWN　缺可配对位号。')
        exercises0={d['code']:d for d in ex['docs']};options=[]
        if exercises0:quiz.append(dict(n=n,g=g,name=v['name'],docs=ex['docs']))
        for d in v['docs']:
            c=d['code'];notes=d['notes'];summary[c[0]]+=1
            card.extend([f"## {c}　{md(d.get('title'))}",f"板组 `{d.get('board')}`　UUID `{d['uuid']}`　原行 {d['first']}～{d['last']}"])
            if c.startswith('B'):
                board=next(p for p in a['boards']if p['uuid']==d['uuid']);objs=next(p for p in b['boards']if p['uuid']==d['uuid'])['objects']
                conf=[p for p in board['pins']if p['state']not in ('BOTH','GROUP')]
                pending=[dict(id=i,ref=o['ref'],pin=k,net=net,line=row,candidates=count)for i,o in objs.items()for k,net,row,count in o['unresolved']]
                details.append(dict(code=c,uuid=d['uuid'],outline=notes['outline'],otherPins=conf,unresolved=pending))
                states=notes['pinStates'];status.update(states);modes[notes['outline']]+=1
                u=next(r['state']for r in d['checks']if r['check']=='4-PIN');amt=states.get('CONFLICT',0)
                if u=='UNKNOWN':summary['缺整板定位']+=1
                summary['待定位']+=len(pending)
                if amt or pending or u=='UNKNOWN'or notes['outline']!='EXACT_JOIN':
                    todo[-1]+=f"\n[{tag} {c}]({quote(link)}) | {notes['outline']} | {u} | {len(pending)} | {amt} | [脚号与行]({risk})"
                card.append(f"轮廓 {notes['outline']}，拼板标记 {notes['panel']}，待定位 {len(pending)}。"+'　'.join(k+' '+str(num)for k,num in states.items()))
                if amt:
                    p=notes['examples']['CONFLICT'];card.append(f"例　原行 {p['line']}，{md(p['ref'])}.{md(p['pad'])}，板网 {md(p['net'])}，页侧候选 {md(p.get('labels'))}。先查同版器件和别名，禁止据此改网。")
            else:card.append(f"构图模式 {notes['form']}，有位号实例 {notes['parts']}，图签相交候选 {notes['titleHits']}。")
            card.append(f"可量测文字 {notes['visible']}，关闭位号 {notes['hiddenRef']}。")
            table=['检查 | 期望 | 回读 | 差异 | 状态','---|---:|---:|---:|---']
            for r in d['checks']:
                counts[r['check']]+=r['expected'];table.append(f"{r['check']} | {r['expected']} | {r['actual']} | {r['mismatch']} | {r['state']}")
            card.append('\n'.join(table))
            if c in exercises0:
                z=exercises0[c];require(z['retest']=='MATCH_BASELINE','恢复')
                summary['演练文档']+=1;table=['模拟错录 | 原行 | 错值 → 原值 | 复核','---|---|---|---']
                for t in z['tests']:
                    ds[t['check']]+=1;options.append((c,t))
                    table.append(f"{t['check']} {t['action']} | {t['line']} | {md(json.dumps(t['wrong'],ensure_ascii=False))} → {md(json.dumps(t['correct'],ensure_ascii=False))} | 已恢复至基线")
                card.append('\n'.join(table))
                card.append(f"`python -B -X utf8 08_Skills/jlc-drawing-replay/scripts/audit.py row {n} {c} {z['tests'][0]['line']}`")
            else:card.append('无适合本次错录的字段，未做注入。')
        write(L7/risk,dict(**sub(v,'uid no sourceSHA'),boards=details))
        save(L7/link,'\n\n'.join(card));groups[g].append((tag,link,v,options))
    for g,items in sorted(groups.items()):
        directory.append('## '+md(g));qa.append('## '+md(g));seen=set()
        for tag,link,v,opts in items:
            directory.append(f"[{tag}　{md(v['name'])}]({quote(link)})　文档 {len(v['docs'])}，未知检查 {v['stats'].get('UNKNOWN',0)}，模拟错录 {len(opts)}")
            for c,t in opts:
                layer=t['check'][0]
                if layer in seen:continue
                seen.add(layer);qa.append(f"第 {layer} 层　[{tag} {c}]({quote(link)})　{t['action']}。查 `python -B -X utf8 08_Skills/jlc-drawing-replay/scripts/audit.py row {int(tag)} {c} {t['line']}`，写下正确值及不能据此得出的结论。")
        if len(seen)<6:qa.append('本类无相应练习的层次　'+str(sorted(set('123456')-seen)))
    require(all(summary[k]==v for k,v in log['stats'].items()),'总计不符')
    info=dict(stats=summary,objects=counts,drills=ds,modes=modes,pins=status)
    write(L7/'汇总.json',info);print(info)
    for name,parts in [('第七层目录',directory),('分类练习',qa),('待查目录',todo)]:save(L7/(name+'.md'),'\n\n'.join(parts)+'\n')
    save(L7/'纠错练习.html',Path(__file__).with_name('audit_view.html').read_text('utf-8-sig').replace('/*DATA*/null',js(quiz)))
    runs=['# 六组实操','先运行第一条，预期退出码 2。解释原因后再运行第二条，预期退出码 0。完整输出见[原始日志](六组实操.json)。']
    for j,r in enumerate(read(L7/'六组实操.json'),1):
        runs.extend([f"## {j}　{r['title']}",r['prompt']])
        for t in r['trials']:
            prog,args=t['cmd'].split(' ',1);runs.append(f"`python -B -X utf8 08_Skills/jlc-drawing-replay/scripts/{prog}.py {args}`　核对输出 `{t['marker']}`。")
        runs.append(r['limit'])
    save(L7/'六组实操.md','\n\n'.join(runs))
if __name__=='__main__':build()
