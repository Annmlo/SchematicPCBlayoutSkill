"""Archive, geometry, identity, contrast and collision tests. No EDA actions."""
from space_cards import *
from space_measure import MM,arc,points,outline
import unittest,copy,subprocess
from urllib.parse import unquote
class SpaceTests(unittest.TestCase):
    def test_archive(self):
        tree=read(L3/'来源核对/前台只读.json')['tree'];cat=read(OUT/'目录.json')
        live={i:g for g,(_,ids)in tree.items()for i in ids}
        self.assertEqual(set(live),{x['uid']for x in cat})
        self.assertEqual([x['no']for x in cat if x['group']!=live[x['uid']]],list(range(163,203)))
        for n in (10001,10008):
            with self.assertRaises(ValueError):project(n)
        self.assertFalse(project(160)['boards'])
    def test_coverage_and_joins(self):
        files=read(L3/'图册索引.json');summary=read(L3/'第三层汇总.json')
        self.assertEqual(len(files),252)
        scan={v['no']:v for v in read(L3/'重读清单.json')if v['state']=='READ'}
        mt={v['no']:v for v in read(L3/'量测清单.json')if v['state']=='MEASURED'}
        totals=Counter();metric=Counter();modes=Counter()
        for n,g,title,count,rel in files:
            with self.subTest(no=n):
                v=project(n);d=read(raw(n));orig=read(path(n))
                self.assertEqual({x['sourceSHA']for x in (scan[n],mt[n],d,v,orig)},{orig['sourceSHA']})
                self.assertEqual(d['stats'],scan[n]['stats']);self.assertEqual(v['stats'],mt[n]['stats'])
                self.assertEqual(d['stats']['records'],orig['records']);totals.update(d['stats']);metric.update(v['stats'])
                self.assertEqual(len(v['boards']),count);self.assertEqual(len(d['boards']),count)
                txt=(L3/rel).read_text('utf8')
                script=(L3/'图册数据'/f'{n:03}.js').read_text('utf8')
                self.assertTrue(script.startswith('window.loadPCB(')and script.endswith(');\n'))
                no,plots=json.loads(script[len('window.loadPCB('):-3])
                self.assertEqual((no,len(plots)),(n,count))
                for b,s,p in zip(v['boards'],d['boards'],plots):
                    self.assertEqual((b['uuid'],b['board']),(s['uuid'],s['board']))
                    self.assertIn(b['uuid'],txt)
                    self.assertEqual(len(b['objects']),s['active'].get('COMPONENT',0))
                    ids=[a['id']for a in b['objects']]
                    self.assertEqual(ids,[a[0]for a in p['parts']]);self.assertEqual(p['code'],b['code'])
                    self.assertEqual(len(b['holes']),len(p['holes']))
                    modes[b['outline']['mode']]+=1
                    self.assertEqual(b['outline']['rows'],[a['line']for a in s['figures']if a.get('layerId')==11 and a['type']!='REGION'])
                    self.assertEqual(len(b['blocks']),len(p['groups']))
                    self.assertEqual(len(b['nets']),len(p['nets']))
                    mapping={(s,k,o['id'])for o in b['objects'] for s,j,k,y in o['sources']if k and y}
                    self.assertEqual(mapping,{(g['page'],g['line'],i) for g in b['blocks'] for i in g['ids']})
                    self.assertTrue(all(0<=r['fraction']<=1 for k,r in b['occupancy'].items()if k in ('1','2')))
        self.assertEqual((totals['records'],totals['pcbRows'],totals['objects'],totals['boards']),(7630818,1887900,49047,464))
        self.assertEqual(modes,Counter(summary['outline']))
        self.assertEqual((metric['top'],metric['bottom'],metric['mixedZones']),(36731,12299,381))
        for k,x in metric.items():self.assertEqual(x,summary['stats']['全部'][k])
    def test_correct_identity(self):
        b=get(4,'B02')
        from replay import load
        ids={v['code']:v['uuid'] for v in load(4)['docs']}
        self.assertEqual(b['uuid'],ids['B02'])
        self.assertEqual(b['sheets'][0]['uuid'],ids['S01'])
        self.assertEqual(b['outline']['sizeMM'],[35,57.5])
        self.assertEqual(get(4,'B01')['sheets'][0]['code'],'S03')
        with self.assertRaises(ValueError):get(4,'B04')
    def test_mechanical(self):
        b=get(171,'B01');self.assertEqual(b['outline']['sizeMM'],[71,47])
        a=one(b,'SW1');c=detail(171,b,'SW2')
        self.assertAlmostEqual((c['x']-a['x'])*MM,23,4)
        self.assertEqual(one(b,'USB1')['x'],c['x'])
        self.assertEqual(c['silkRows'],list(range(254,266))+[267,271,272])
        self.assertAlmostEqual((c['silkPolyEnvelope'][2]-c['silkPolyEnvelope'][0])*MM,19.05,4)
        self.assertAlmostEqual((c['body'][2]-c['body'][0])*MM,2,4)
        self.assertEqual(len(b['markers']),6)
        self.assertAlmostEqual(next(v for v in c['holes']if v['pin']=='0')['shape']['width']*MM,5,4)
    def test_open_and_near(self):
        b=get(3,'B01');self.assertEqual(b['outline']['mode'],'OPEN')
        with self.assertRaises(ValueError):probe(b,1,[0,0,10,10])
        f=dict(figures=[dict(type='POLY',line=7,layerId=11,path=[0,0,'L',100,0,100,60,0,60,0,.005])])
        self.assertTrue(outline(f)[0]['mode'].startswith('NEAR_'))
        f['figures'][0]['path'][-1]=5
        self.assertIsNone(outline(f)[1])
    def test_curves_and_slots(self):
        p=arc((1,0),(0,1),90)
        self.assertTrue(all(abs(math.hypot(*q)-1)<.00001 for q in p))
        o,q=outline(dict(figures=[dict(type='POLY',line=i,layerId=11,path=path) for i,path in enumerate([['R',-10,0,200,120,0,5],['CIRCLE',50,-40,15]])]))
        self.assertEqual(len(o['rings']),2)
        self.assertAlmostEqual(q.area,200*120-100+25*math.pi-225*math.pi,delta=.2)
    def test_reset_and_domains(self):
        b=get(20005,'B01');z=zone(b,'S01',4088)
        self.assertEqual({a['ref']:a['layerId']for a in z['objects']},{'SW1':1,'C17':2,'R14':2})
        self.assertEqual({a['ref']for a in findnet(b,'NRST')['objects']},{'SW1','C17','R14','U1'})
        self.assertEqual(one(b,'H2')['match'],'FOOTPRINT?')
        self.assertEqual(len(zone(b,'S01',4096)['ids']),4)
    def test_probes(self):
        b=get(6,'B01');t=probe(b,1,[65,65,95,95])
        self.assertEqual(t['status'],'REVIEW')
        self.assertEqual(len([v for v in t['hits']if 'COPPER'in v]),2)
        self.assertTrue(any('9015' in v for v in t['hits']))
        self.assertTrue(any('板边' in v for v in probe(b,2,[-10,-10,1,1])['hits']))
        self.assertEqual(b['stats']['componentZones'],0)
        self.assertEqual(get(11,'B01')['stats']['componentZones'],5)
    def test_trial(self):
        data=read(REF/'第三层试排.json')
        self.assertEqual(check(data)['status'],'MODEL_ONLY')
        self.assertEqual(len(check(data)['oppositeReview']),1)
        for group,idx,field,value in [('reserve',0,'circle',[4,21,3]),('reserve',0,'circle',[3.4,28,3]),('reserve',2,'atEdge',False),
               ('zones',3,'box',[31,24,39,31]),('zones',3,'box',[46,22,55,30]),('zones',3,'face','T'),('channels',0,'box',[19.5,12,25,20])]:
            v=copy.deepcopy(data);v[group][idx][field]=value
            self.assertEqual(check(v)['status'],'STOP',value)
        data['unit']='mil'
        with self.assertRaises(ValueError):check(data)
    def test_contrast(self):
        d=read(L3/'分组证据.json')
        self.assertEqual((len(d['comparisons']),sum(c['ratio']<1 for c in d['comparisons'])),(120,117))
        b=get(20001,'B04');c=contrast(b)[0]
        self.assertAlmostEqual(c['ratio'],1.4437,3)
        # Recalculate pair distances independently of the vectorized report.
        lookup={o['id']:o for o in b['objects']};values=defaultdict(list)
        candidates=[(a['line'],lookup[i])for a in b['blocks']if len(a['ids'])>=3 for i in a['ids']]
        for (x,u),(y,v)in itertools.combinations(candidates,2):
            values[x==y].append(math.hypot(u['x']-v['x'],u['y']-v['y']))
        self.assertAlmostEqual(statistics.median(values[True]),c['within'][2],4)
        self.assertAlmostEqual(statistics.median(values[False]),c['between'][2],4)
    def test_links_and_category(self):
        self.assertEqual(len(QUEST),22)
        for p in L3.rglob('*.md'):
            for url in re.findall(r'(?<!\\)\]\(([^)]+)\)',p.read_text('utf8')):
                self.assertTrue((p.parent/unquote(url.split('#')[0])).exists(),(p,url))
    def test_cli(self):
        for args,rc in [('probe 6 B01 1 65 65 95 95',2),('show 10001',2),('area 6 B01 9026',0),('net 20005 B01 NRST',0),('zone 4 B02 S03 4088',2)]:
            p=subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'space.py'),*args.split()],capture_output=True)
            self.assertEqual(p.returncode,rc,p.stderr)
            if args.startswith('area'):self.assertEqual(json.loads(p.stdout)['areas'][0]['layerId'],2)
            if args.startswith('net'):self.assertEqual(len(json.loads(p.stdout)['boardPins']),5)
if __name__=='__main__':unittest.main(verbosity=2)
