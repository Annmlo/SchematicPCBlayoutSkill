"""Regression suite for the second-layer corpus and layout exercises. Run from workspace root."""
import unittest,subprocess,copy
from urllib.parse import unquote
from compose_cards import *
class Composition(unittest.TestCase):
    def test_scope(self):
        cat=read(OUT/'目录.json')
        snapshot=read(L2/'来源核对/前台只读.json')
        folder=LIB/'归档记录'
        prior=read(folder/'分类回读.json')
        moved=read(folder/'移动记录20261219_160711_345773.json')
        here={(g,i) for g,(_,ids)in snapshot['tree'].items() for i in ids}
        saved={(v['group'],v['uid']) for v in cat}
        self.assertEqual({i for g,i in here},{i for g,i in saved})
        self.assertEqual({(g,i) for g,(_,ids)in prior.items() for i in ids},saved)
        diff=read(L2/'来源核对/分类差异.json')
        self.assertEqual([x['no'] for x in diff],list(range(163,203)))
        self.assertEqual(here-saved,{(x['foreground'],x['uid']) for x in diff})
        self.assertEqual(saved-here,{(x['archive'],x['uid']) for x in diff})
        self.assertEqual({(x['uid'],x['archive'],x['groupID']) for x in diff},
                         {(i,g,c) for i,n,g,c,k in moved if k is True and prior[g][0]==c})
        self.assertEqual(len(cat),254)
        self.assertEqual([x['no'] for x in cat if x['state']=='MISSING'],[10001,10008])
        for n in (10001,10008):
            with self.assertRaises(ValueError):project(n)
        for n in (79,102):self.assertFalse(project(n)[0]['pages'])
        for n in (16,161):self.assertFalse(getpage(n,'S01')[0]['components'])
    def test_all_pages(self):
        idx=read(L2/'图册索引.json')
        summary=read(L2/'汇总.json')
        scans={i['no']:i for i in read(L2/'重读清单.json') if i['state']=='READ'}
        ms={i['no']:i for i in read(L2/'量测清单.json') if i['state']=='MEASURED'}
        self.assertEqual(len(idx),252);self.assertEqual(set(scans),set(ms));self.assertEqual(set(scans),{x[0] for x in idx})
        self.assertEqual(dict(summary['sources']),{n:v['sourceSHA']for n,v in ms.items()})
        totals=Counter();mt=Counter()
        for n,g,name,count,rel in idx:
            with self.subTest(project=n):
                d,r=project(n);src=read(path(n));totals.update(d['stats']);mt.update(r['stats'])
                self.assertEqual(src['sourceSHA'],scans[n]['sourceSHA']);self.assertEqual(src['sourceSHA'],ms[n]['sourceSHA'])
                self.assertEqual(scans[n]['stats'],d['stats']);self.assertEqual(ms[n]['stats'],r['stats'])
                sch=[x for x in src['docs'] if x['type']=='SCH_PAGE']
                self.assertEqual(len(sch),count)
                self.assertEqual([(v['uuid'],v['sha256'])for v in sch],[(p['uuid'],p['sha256'])for p in d['pages']])
                card=(L2/rel).read_text('utf8')
                self.assertEqual(len(re.findall('^## S[0-9]+',card,re.M)),count)
                view=(L2/'图册数据'/f'{n:03}.js').read_text('utf8')
                self.assertTrue(view.startswith('window.setProject(') and view.endswith(');\n'))
                k,aa=json.loads(view[len('window.setProject('):-3]);self.assertEqual((k,len(aa)),(n,count))
                for p,q,a in zip(d['pages'],r['pages'],aa):
                    self.assertIn(p['uuid'],card)
                    self.assertEqual(a['code'],p['code'])
                    self.assertEqual(p['active'].get('COMPONENT',0),len(p['components'])+len(p['sheets'])+len(p['flags']))
                    self.assertEqual(len(p['components']),q['count']);self.assertEqual(q['count'],len(a['parts']))
                    self.assertEqual(len(p['segments']),sum(q['lines']['counts'].values()));self.assertEqual(p['segments'],a['lines'])
                    self.assertEqual(len(q['boxes']),len(p['rects']))
                    ids=set(c['id'] for c in p['components'])
                    owned=[i for b in q['boxes']for i in b['ids']]+q['ungrouped']
                    self.assertEqual(Counter(owned),Counter(ids))
                    for run in q['runs']:
                        self.assertTrue(set(run['ids'])<=ids and len(run['ids'])>=3 and run['pitch']>0)
                        b=run['bus']
                        if b and b['state']=='PAIRED':
                            self.assertTrue(b['boards'] and all(x['complete'] for x in b['boards'].values()))
                            self.assertTrue(all(t['continuous'] and t['lines'] for t in b['sides']))
                            self.assertNotEqual(*[t['names']for t in b['sides']])
        self.assertEqual(totals,Counter(summary['raw']));self.assertEqual(mt,Counter(summary['stats']))
        self.assertEqual((totals['pages'],totals['parts'],totals['segments'],mt['PAIRED'],mt['SPLIT']),(1200,47295,207783,146,1242))
    def test_paper_and_annotations(self):
        p,q=getpage(1,'S01')
        self.assertEqual(q['titleBlock'],[943,-190,1645,-10])
        self.assertEqual(q['zones'],5)
        self.assertEqual(sum(b['box'][3]==-200 for b in q['boxes']),3)
        self.assertEqual(sum(t['y']==-765 and t['fontSize']==20 for t in p['text']),3)
        p,q=getpage(6,'S01')
        self.assertEqual((q['zones'],len(q['offBoxes'])),(0,8))
        self.assertEqual(q['inner'],[10,-572,816,-10])
    def test_transfer(self):
        p,q=getpage(6,'S01');r=pick(p,q,'C27');self.assertEqual(r['pitch'],20)
        self.assertEqual([s['names'] for s in r['bus']['sides']],[['GND'],['VBUS']])
        v=draft(p,q,r,[150,-250],30)
        self.assertEqual(v['placed'][-1]['anchor'],[390,-250])
        self.assertEqual([a[:3]for a in v['placed'][0]['attrs']],[['Designator',150,-255],['Value',150,-235]])
        self.assertEqual(v['pinsByNumber']['1'][0],[150,-230])
        self.assertEqual(v['pinsByNumber']['2'][0],[150,-270])
        for ori,step in [([151,-250],30),([150,-250],15),([150,-250],27)]:
            with self.assertRaises(ValueError):draft(p,q,r,ori,step)
    def test_rail_breaks(self):
        p,q=getpage(6,'S01');m=copy.deepcopy(p)
        m['segments']=[v for v in m['segments']if v[0]!=8181]
        self.assertEqual(pick(m,layouts(m),'C27')['bus']['state'],'OPEN')
        p['boardEvidence']={}
        self.assertEqual(pick(p,layouts(p),'C27')['bus']['state'],'SHEET')
    def test_split(self):
        p,q=getpage(10003,'S02');r=pick(p,q,'C5')
        self.assertEqual((len(r['ids']),r['pitch'],r['bus']['state']),(8,45,'SPLIT'))
        self.assertEqual(r['bus']['sides'][0]['names'],['VCAP1','VCAP2','VDD2'])
        with self.assertRaisesRegex(ValueError,'拒绝'):draft(p,q,r,[0,0])
    def test_ports(self):
        p,q=getpage(2,'S05')
        for name in ['SDA','SCL']:self.assertEqual([s[-1]for s in q['nets'][name]['stubs']],[25,30])
        p,q=getpage(14,'S42')
        self.assertIn('S05',q['otherPages']['CAN0_RX_M0'])
        self.assertEqual([s[-2:]for s in q['nets']['CAN0_RX_M0']['stubs']],[['V',30],['H',60]])
    def test_unequal_channels(self):
        p,q=getpage(3,'S01')
        self.assertEqual(len(byref(p,'U12')),2)
        self.assertEqual([byref(p,'R'+str(i))[0]['y']for i in range(9,13)],[-755,-625,-465,-315])
        with self.assertRaisesRegex(ValueError,'多单元'):pick(p,q,'U12')
    def test_reset(self):
        p,q=getpage(20005,'S01');v=lookup(p,q,'NRST')
        self.assertEqual(v['zones'],[4088,4092,4094])
        self.assertEqual(len(v['boardRows']),4)
        self.assertEqual(v['noPairedEvidence'],[['H2','4','e1754']])
        self.assertEqual(len([b for b in q['lanes'] if b[0] in range(4085,4090) and b[1] in range(4085,4090) and b[-1]==5]),4)
    def test_sheet_practice(self):
        ex=read(REF/'第二层试排.json');r=arrange(ex)['slots']
        self.assertEqual(r['采样输出']['box'],[785,-795,1115,-505])
        ex['rows'][1][1]['content'][1]=290
        with self.assertRaisesRegex(ValueError,'预留'):arrange(ex)
        ex['rows'][0][1]['labelWidth']=800
        with self.assertRaisesRegex(ValueError,'内框'):arrange(ex)
    def test_cli(self):
        for args,rc in [('check 6 S01 C27',0),('check 10003 S02 C5',2),('show 10001',2),('page 3 S98',2),('net 3 S01 absent_net',2)]:
            r=subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'compose.py'),*args.split()],capture_output=True)
            self.assertEqual(r.returncode,rc,r.stderr)
            if args.startswith('check'):self.assertTrue(json.loads(r.stdout)['byPin'])
    def test_categories_and_links(self):
        p=read(L2/'分类比较.json');c=p['summary']['总计']['counts']
        self.assertEqual((c['工程'],len(p['projects']),len(p['summary'])-1),(248,248,22))
        self.assertEqual(c['无框有列']+c['有框有列'],874)
        self.assertEqual(len(re.findall('^## ',(L2/'22类构图练习.md').read_text('utf8'),re.M)),22)
        for f in L2.rglob('*.md'):
            for s in re.findall(r'(?<!\\)\]\(([^)]+)\)',f.read_text('utf8')):
                self.assertTrue((f.parent/unquote(s.split('#')[0])).exists(),(f,s))
if __name__=='__main__':unittest.main(verbosity=2)
