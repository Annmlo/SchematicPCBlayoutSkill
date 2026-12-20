"""Independent local tests of Layer 1. Does not connect to EDA or edit projects."""
from circuit import *
import unittest,shlex
from urllib.parse import unquote
SK=ROOT/'08_Skills/jlc-drawing-replay'
def board(n,c='B01'):return get(item(n),c)
def pin(b,label):return b['pins'][pad(b,label)]
class CircuitTests(unittest.TestCase):
    def test_population_and_crossrefs(self):
        cat=read(OUT/'目录.json')
        raw={x['no']:x for x in read(L1/'原包重读.json')}
        snaps=read(L1/'来源核对/前台只读.json')['tree']
        self.assertEqual({v for g in snaps.values() for v in g[1]},{x['uid'] for x in cat})
        audits={x['no']:x for x in read(L1/'独立端点回读.json')}
        info={x['no']:x for x in read(L1/'图板关联.json')}
        self.assertEqual(set(raw),{x['no'] for x in cat});self.assertEqual(set(info),set(raw))
        counts=Counter();proof=Counter()
        for x in cat:
            n=x['no']
            if x['state']=='MISSING':
                self.assertEqual(raw[n]['state'],'MISSING')
                with self.assertRaises(ValueError):item(n)
                continue
            d=item(n);src=read(base(n));digest=sha(rawpath(x).read_bytes())
            for q in (d,src,raw[n],info[n]):self.assertEqual(q['sourceSHA'],digest)
            self.assertTrue(card(d).exists())
            self.assertEqual(audits[n]['state'],'CHECKED')
            self.assertEqual(audits[n]['sourceSHA'],digest)
            self.assertEqual(audits[n]['stats'].get('PAD_NET',0),src['stats'].get('padRecords',0))
            for key in OK:self.assertEqual(audits[n]['stats'].get(key,0),d['stats'].get(key,0))
            self.assertEqual(src['records'],x['records'])
            self.assertEqual(len(d['pages']),x['sch']);self.assertEqual(len(d['boards']),x['pcb'])
            counts.update(src['stats'])
            self.assertEqual(sum(len(q['members']) for q in d['pages']),x['sRef'])
            self.assertEqual(sum(len(q['wires']) for q in src['docs'] if 'wires' in q),x['wires'])
            self.assertEqual(sum(len(b['pins']) for b in d['boards']),src['stats']['padRecords'] if d['boards'] else 0)
            pages={q['code']:q for q in src['docs'] if 'parts' in q}
            for b in d['boards']:
                self.assertEqual(b['pages'],[k for k,p in pages.items() if p['board'] and p['board']==b['board']])
                supports=defaultdict(set)
                for j,p in enumerate(b['pins']):
                    if p['state']=='GROUP':supports[p['page'],p['wires'][0],p['net']].add((p['id'],p['pad']))
                for j,p in enumerate(b['pins']):
                    proof[p['state']]+=1
                    if p['state'] not in OK:continue
                    q=pages[p['page']];c=b['devices'][p['id']]
                    self.assertTrue(b['board'] and c['uid'] and p['net'])
                    self.assertEqual(q['board'],b['board'])
                    self.assertIn(j,b['nets'][p['net']]);self.assertEqual(c['ref'],p['ref'])
                    self.assertTrue(any(v[:2]==[q['code'],p['obj']] for v in c['sources']))
                    if c['state']=='LOCAL_PADS':
                        self.assertTrue(c['compare'] and all(v[2][:2]==v[3][:2] for v in c['compare']))
                    if p['state']=='BOTH':
                        self.assertEqual({v for w in p['wires'] for v in q['wires'][w]['names']},{p['net']})
                    else:
                        self.assertEqual(len(p['wires']),1)
                        self.assertFalse(q['wires'][p['wires'][0]]['names'])
                        self.assertGreaterEqual(len(supports[p['page'],p['wires'][0],p['net']]),2)
                for link in b['links']:
                    if link['grade']=='图板有据':
                        self.assertTrue(all(b['pins'][j]['state'] in OK for j in link['pads']))
                for path_ in b['paths']:
                    p=b['pins']
                    ids=[j for k in ('input','output','load','back') for j in path_[k]]
                    self.assertTrue(all(p[j]['state'] in OK for j in ids))
                    self.assertEqual(p[path_['output'][-1]]['net'],path_['rail'])
                    self.assertEqual({p[j]['net'] for j in path_['load']},{path_['rail']})
                    self.assertEqual({p[j]['net'] for j in path_['back']},{path_['ground']})
                    self.assertNotEqual(path_['source'],path_['target'])
        self.assertEqual(proof,Counter(read(L1/'证据统计.json')['states']))
        self.assertEqual(sum(proof.values()),counts['padRecords'])
    def test_manual_traces(self):
        doc=(SK/'references/第一层电路理解.md').read_text('utf8')
        traces=[shlex.split(v) for v in re.findall(r'^python -X utf8 \$c trace (.+)$',doc,re.M)]
        self.assertGreaterEqual(len(traces),10)
        for n,b,*pts in traces:
            q=board(int(n),b)
            if n in ('10003','20022'):
                with self.assertRaises(ValueError):trace(q,pts)
            else:self.assertTrue(trace(q,pts))
    def test_identity_and_variant(self):
        self.assertEqual(board(4,'B02')['pages'],['S01'])
        self.assertEqual(board(2,'B04')['pages'],['S05'])
        self.assertEqual(pin(board(2,'B04'),'U29.17')['net'],'SDA')
        self.assertEqual(pin(board(2,'B04'),'U29.16')['net'],'SCL')
        self.assertEqual(board(2,'B04')['devices'][findref(board(2,'B04'),'U29')]['state'],'LOCAL_PADS')
        self.assertEqual(board(94)['devices'][findref(board(94),'RF1')]['state'],'FOOTPRINT?')
    def test_multisection(self):
        b=board(3)
        self.assertEqual(len(b['devices'][findref(b,'U12')]['sources']),2)
        self.assertNotEqual(pin(b,'U12.1')['obj'],pin(b,'U12.7')['obj'])
        self.assertEqual(pin(b,'U12.1')['net'],'XJ-R')
        self.assertEqual(pin(b,'U12.7')['net'],'XJ-MR')
        with self.assertRaises(ValueError):trace(b,['U12.1','U12.7'])
    def test_feedback_not_short(self):
        b=board(1)
        self.assertNotEqual(pin(b,'C10.2')['net'],pin(b,'C10.1')['net'])
        self.assertTrue(any(r['rule']=='输出到输入的无源支路' and {fmt(b['pins'][j]) for j in r['pads']}=={'U5.1','U5.4','C10.2','C10.1'} for r in b['links']))
        b=board(6)
        self.assertTrue(any(r['rule']=='反馈脚与双电阻' and len(r['pads'])==5 for r in b['links']))
        self.assertTrue(any(r['rail']=='+5V' and [fmt(b['pins'][j]) for j in r['output']]==['U8.9','L2.1','L2.2'] for r in b['paths']))
        with self.assertRaises(ValueError):trace(b,['U8.9','U9.1'])
    def test_different_domains(self):
        b=board(10003)
        self.assertEqual([pin(b,'U12.'+n)['net'] for n in ('1','11','8')],['DGND','SW2','PGND'])
        self.assertEqual([pin(b,'C'+n+'.1')['net'] for n in ('5','6','79')],['VCAP1','VCAP2','VDD2'])
        with self.assertRaises(ValueError):trace(b,['U12.1','U12.8'])
    def test_unknown_and_alias(self):
        b=board(20022)
        p=pin(b,'U77.7')
        self.assertEqual((p['labels'],p['net'],p['state']),(['I2C1_SCL'],'ES8388_SCL','CONFLICT'))
        with self.assertRaises(ValueError):trace(b,['U77.7','R178.1'])
        with self.assertRaises(ValueError):trace(board(20005),['H2.4','C17.2'])
        self.assertEqual(item(160)['boards'],[]);self.assertEqual(item(102)['pages'],[])
        self.assertFalse(item(79)['pages'] or item(79)['boards'])
    def test_links_and_all_categories(self):
        cases=read(SK/'references/第一层案例.json')
        self.assertEqual(len({item(c['no'])['group'] for c in cases}),22)
        for c in cases:
            b=board(c['no'])
            for name in c['nets']:self.assertGreaterEqual(len(b['nets'][name]),2)
        for f in [*L1.rglob('*.md'),L1.parent/'七层训练进度.md']:
            for url in re.findall(r'\]\(([^)]+)\)',f.read_text('utf8')):
                self.assertTrue((f.parent/unquote(url)).exists(),(f,url))
    def test_short_symbol_is_a_clue_only(self):
        d=item(170);q=source(d,'S04');b=get(d,'B01')
        for gid,line,other,ref in [('e2044',11605,'e1734','R112.2'),('e2104',11617,'e1739','R114.1')]:
            self.assertTrue(any(v[1]==line and v[-1]==other for v in nearby(q,gid)))
            self.assertEqual(pin(b,ref)['state'],'UNTITLED')
        doc=(SK/'references/第一层示范答卷.md').read_text('utf8')
        traces=[shlex.split(v) for v in re.findall(r'^python -X utf8 \$c trace (.+)$',doc,re.M)]
        self.assertEqual(len(traces),5)
        for n,code,*pts in traces[:-1]:self.assertTrue(trace(board(int(n),code),pts))
        with self.assertRaises(ValueError):trace(b,traces[-1][2:])
    def test_channels_do_not_jump(self):
        b=board(3)
        self.assertTrue(trace(b,['U8.4','U12.3','U12.1','U7.27']))
        with self.assertRaisesRegex(ValueError,'不同原理图单元'):trace(b,['U8.4','U12.3','U12.7','U7.24'])
    def test_broken_chain(self):
        with self.assertRaises(ValueError):trace(board(20005),['USB1.2','LDO1.1','U1.7','R14.1'])
        with self.assertRaises(ValueError):trace(board(20005),['USB1.2'])
        with self.assertRaises(ValueError):trace(board(20005),['USB1.2','USB1.2'])
if __name__=='__main__':unittest.main(verbosity=2)
