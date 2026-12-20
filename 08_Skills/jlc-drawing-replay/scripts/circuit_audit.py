"""Independently re-read source PAD_NET, symbol PIN and LINE endpoints for Layer 1 claims."""
from circuit import *
from circuit_scan import batch
def check(ok,msg):
    if not ok:raise ValueError(msg)
def audit(n):
    d=item(n);archive=load(n);areas={q['code']:q for q in archive['docs']}
    stats=Counter()
    with zipfile.ZipFile(rawpath(archive)) as z:
        raw=z.read(entry(z)).split(b'\n')
    def fetch(k):
        a,b=raw[k-1].split(b'||',1);h=json.loads(a)
        return h,json.loads(b.rstrip(b'\r').removesuffix(b'|'))
    # Independently parse only the rows relevant to each schematic page.
    for b in d['boards']:
        board=areas[b['code']];index=defaultdict(list)
        for p in b['pins']:
            k=p['line'];check(board['first']<=k<=board['last'],k)
            h,v=fetch(k);val_=json.loads(h['id'])
            check(h['type']=='PAD_NET' and val_[1]==p['id'] and str(val_[2])==p['pad'] and val(v.get('padNet'))==p['net'],k)
            stats['PAD_NET']+=1
            if p['state'] in OK:index[p['page']].append(p)
        for page,pp in index.items():
            q=areas[page];objects={};segments=defaultdict(set);nets={}
            check(board['board'] and q['board']==board['board'],page)
            for k in range(q['first'],q['last']+1):
                a=raw[k-1]
                if not any(t in a[:70] for t in (b'"COMPONENT"',b'"LINE"',b'"ATTR"')):continue
                if a.rstrip(b'\r').endswith(b'|||'):continue
                h,v=fetch(k)
                if h['type']=='COMPONENT':objects[h['id']]=v
                if h['type']=='ATTR' and v.get('key') in ('NET','Global Net Name') and v.get('value'):
                    nets[v.get('parentId')]=v['value']
                if h['type']=='LINE':
                    for prefix in ('start','end'):
                        segments[v.get('lineGroup')].add((round(v[prefix+'X'],5),round(v[prefix+'Y'],5)))
            for p in pp:
                h,v=fetch(p['lib']);check(h['type']=='PIN',p['lib'])
                c=objects[p['obj']];angle=math.radians(-(c.get('rotation') or 0))
                w=complex(v['x'],v['y'])*complex(math.cos(angle),math.sin(angle))
                pt=(round(c['x']+(-w.real if c.get('isMirror') else w.real),5),round(c['y']+w.imag,5))
                check(p['wires'] and all(pt in segments[gid] for gid in p['wires']),[p['line'],pt])
                if p['state']=='BOTH':check({nets[k] for k in p['wires'] if k in nets}=={p['net']},p['line'])
                else:check(all(k not in nets for k in p['wires']),p['line'])
                stats[p['state']]+=1
                if c.get('isMirror'):stats['mirror']+=1
    return dict(no=n,state='CHECKED',sourceSHA=archive['sourceSHA'],stats=stats)
def run(n):
    try:return audit(n)
    except Exception as e:
        return dict(no=n,state='ERROR',error=repr(e)[:300])
if __name__=='__main__':batch(run,'独立端点回读.json')
