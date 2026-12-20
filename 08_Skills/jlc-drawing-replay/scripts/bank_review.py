"""Offline checks for a horizontal row of two-pin capacitors in JLC .esch2."""
import argparse
from collections import defaultdict
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[3]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_file(path):
    p = Path(path).resolve()
    require(p.is_relative_to(ROOT), '文件须在本工作区')
    return p.read_text(encoding='utf-8-sig')


def parse_page(text):
    records, uid = {}, None
    for line in text.splitlines():
        head, end = json.JSONDecoder().raw_decode(line)
        require(line[end:end+2] == '||', '记录分隔异常')
        body = line[end+2:].removesuffix('|')
        t = head['type']
        if t == 'DOCHEAD':
            doc = json.loads(body)
            if doc['docType'] == 'SCH_PAGE':
                require(uid is None, '多页合并文件需先分开')
                uid = doc['uuid']
            else:
                require(uid is None, '页后存在其他文档，请单独核对')
        elif uid and t in ('COMPONENT', 'ATTR', 'LINE', 'WIRE'):
            key = t, head['id']
            if body:
                records[key] = json.loads(body)
            else:
                records.pop(key, None)
    require(uid and records, '未读到有效图页')
    return uid, records


def check_exports(old, new):
    for snapshot in (old, new):
        net = snapshot['net']
        require(net.get('projectId') and net.get('components'), '缺工程身份或器件')
        require(isinstance(snapshot['drc'], list), '缺原生检查明细')
        for uid, obj in net['components'].items():
            require(obj['props']['Unique ID'] == uid and isinstance(obj['pinInfoMap'], dict),
                    '唯一 ID 或引脚表不完整 '+uid)
    a, b = old['net'], new['net']
    require(a['projectId'] == b['projectId'], '不同工程，请在同一副本建立前后基线')
    changed = [uid for uid in sorted(set(a['components']) | set(b['components']))
               if a['components'].get(uid) != b['components'].get(uid)]
    require(not changed, '器件或逐脚网络变化 '+str(changed[:10]))
    require(a == b, '网表其他字段变化，请查规则及分组')
    require(old['drc'] == new['drc'], '原生检查条目发生变化，先逐条核对')


def inspect(uid, records, snapshot, refs, plan=False):
    require(len(refs) >= 2 and len(set(refs)) == len(refs), '至少两个不同位号')
    attrs = defaultdict(dict)
    components, lines = {}, defaultdict(list)
    for (kind, key), v in records.items():
        if kind == 'ATTR':
            fields = attrs[v['parentId']]
            if v['key'] in ('Unique ID','Designator','Name','Value','Global Net Name'):
                require(v['key'] not in fields, '同一属性出现多次 '+key)
                fields[v['key']] = v
        if kind == 'COMPONENT':
            components[key] = v
        if kind == 'LINE' and ('WIRE', v.get('lineGroup')) in records:
            lines[v['lineGroup']].append((v['startX'],v['startY'],v['endX'],v['endY']))
    def attr(k, name):
        return attrs[k].get(name, {}).get('value')
    nets, centers, missing, ids = set(), [], [], set()
    for ref in refs:
        hits = [k for k in components if attr(k,'Designator') == ref]
        require(len(hits) == 1, '位号不唯一或缺失 '+ref)
        k = hits[0]
        key = attr(k, 'Unique ID')
        require(key and key not in ids, '缺少或重复唯一 ID '+ref)
        ids.add(key)
        obj = snapshot['net']['components'][key]
        require(obj['props']['Designator'] == ref, '页与网表位号不一致 '+ref)
        pins = obj['pinInfoMap']
        require(set(pins) == {'1','2'}, '只支持脚号为 1 和 2 的两脚件 '+ref)
        pair = tuple(pins[p]['net'] for p in ('1','2'))
        require(all(isinstance(n,str) and n.strip() for n in pair) and pair[0]!=pair[1], '脚网缺失或同网 '+ref)
        nets.add(pair)
        centers.append((components[k]['x'],components[k]['y']))
        value = obj['props'].get('Value')
        require(value, '网表缺容值 '+ref)
        def visible(name):
            a = attrs[k].get(name,{})
            return bool(a.get('valueVisible') and a.get('x') is not None and a.get('y') is not None)
        if not visible('Designator'):
            missing.append(ref+' 位号')
        via_name = visible('Name') and (attr(k,'Name') or obj['props'].get('Name')) in ('={Value}',value)
        via_value = visible('Value') and attr(k,'Value') in (None,value)
        if not (via_name or via_value):
            missing.append(ref+' 容值')
        if via_name and via_value:
            missing.append(ref+' 容值重复')
    require(len(nets)==1, '网络域或脚序不同，拆组核对 '+str(sorted(nets)))
    pair = nets.pop()
    result = dict(page=uid, refs=refs, pinNets=pair, displayReview=missing,
                  nativeIssues=len(snapshot['drc']), rendering='UNKNOWN')
    if plan:
        return dict(result, status='CANDIDATE_ONLY')
    require(not missing, '显示复核 '+str(missing))
    xs = sorted(x for x,y in centers)
    require(len(set(xs))==len(xs) and len({y for x,y in centers})==1, '不适用单排水平母线检查')
    y0 = centers[0][1]
    for net, direction in zip(pair, (1,-1)):
        matches = []
        for k, comp in components.items():
            if attr(k,'Global Net Name') != net:
                continue
            y = comp['y']
            if (y-y0)*direction <= 0 or comp['x'] not in xs:
                continue
            for group, segments in lines.items():
                edges = {tuple(sorted(((x,b),(u,d)))) for x,b,u,d in segments}
                if not all(((x,y),(u,y)) in edges for x,u in zip(xs,xs[1:])):
                    continue
                if all(any(a==c==x and y in (b,d) and
                           min(y0,y)<(d if b==y else b)<max(y0,y)
                           for a,b,c,d in segments) for x in xs):
                    matches.append(group)
        require(len(matches)==1, net+' 母线、标识或分支不符合本检查模型，请逐脚回读')
        result[net+'Group'] = matches[0]
    require(result[pair[0]+'Group']!=result[pair[1]+'Group'], '两条母线误归同组')
    return dict(result,status='STRUCTURE_ONLY')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('page')
    parser.add_argument('baseline')
    parser.add_argument('refs',nargs='+')
    parser.add_argument('--after')
    args=parser.parse_args()
    source=json.loads(read_file(args.baseline))
    now=json.loads(read_file(args.after)) if args.after else source
    check_exports(source,now)
    print(json.dumps(inspect(*parse_page(read_file(args.page)),now,args.refs,not args.after),
                     ensure_ascii=False,indent=2))


if __name__=='__main__':
    try:
        main()
    except (ValueError,KeyError,TypeError,OSError,AttributeError) as e:
        print('STOP',e,file=sys.stderr)
        sys.exit(2)
