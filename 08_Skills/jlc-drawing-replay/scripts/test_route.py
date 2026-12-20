"""Regression tests on source identity, recorded geometry and checked manual row lists."""
from route import *
import unittest,subprocess,copy
from urllib.parse import unquote
class RouteTests(unittest.TestCase):
    def test_scope(self):
        t=read(L5/'前台核对.json')
        self.assertFalse(t['missing'] or t['new'] or t['different'])
        self.assertEqual(t['tree'],read(LIB/'归档记录/分类回读.json'))
        for n in (10001,10008):
            with self.assertRaises(ValueError):board(n,'B01')
    def test_coverage(self):
        totals=Counter();seen=0
        for item in read(L5/'重读清单.json'):
            if item['state']=='MISSING':continue
            n=item['no'];src=load(n);v=read(file5(n));seen+=1
            self.assertEqual(v['sourceSHA'],src['sourceSHA']);self.assertEqual(item['stats'],v['stats'])
            self.assertTrue((L5/'逐工程'/v['group']/f'{n:03}.md').exists())
            totals.update(v['stats']);bs=[q for q in src['docs']if q['type']=='PCB']
            self.assertEqual(len(bs),len(v['boards']))
            for q,b in zip(bs,v['boards']):
                self.assertEqual((q['uuid'],q['board'],q['sha256']),(b['uuid'],b['board'],b['sha256']))
                for key in ['VIA','LINE','ARC','POURED','PAD']:
                    self.assertEqual(q['active'].get(key,0),b['stats'].get(key,0))
                for net in b['nets'].values():
                    lines={x[0]:x for x in net['tracks']}
                    self.assertEqual(len(lines),len(net['tracks']))
                    for v1 in net['nodes']:
                        for k in v1[5]:
                            r=lines[k]
                            self.assertEqual(v1[0],r[2]);self.assertIn(v1[1:3],(r[4:6],r[6:8]))
                    for pad in net['pads']:
                        for k in pad[8]:
                            r=lines[k];self.assertEqual(pad[3],r[2]);self.assertIn(pad[4],(r[4:6],r[6:8]))
        self.assertEqual((seen,totals['records'],totals['boards'],totals['定位脚']),(252,7630818,464,133460))
        self.assertEqual(totals,Counter(read(L5/'汇总.json')['all']))
    def test_both_directions(self):
        v=board(20005,'B01')['nets']['NRST'];rows=[4670,5482,4668,4426,4666]
        a=verify(v,'SW1.2','R14.1',rows);b=verify(v,'R14.1','SW1.2',rows[::-1])
        self.assertEqual(a['planarMil'],96.30033);self.assertEqual(a['planarMil'],b['planarMil'])
        self.assertEqual(a['steps'][1][-1],90);self.assertEqual(b['steps'][3][-1],-90)
        self.assertEqual(a['steps'][3][3:5],[1,2])
        for bad in [rows[:3]+rows[4:],rows[:-1],rows+[4666],[4670,4668,5482,4426,4666],[4670,5482,4668,4434,4666]]:
            with self.assertRaises(ValueError):verify(v,'SW1.2','R14.1',bad)
    def test_cross_net(self):
        v=board(6,'B01')['nets']['$1N35284']
        self.assertEqual(verify(v,'L2.1','U8.9',[8681,8683])['planarMil'],73.99276)
        with self.assertRaises(ValueError):verify(v,'L2.2','U8.9',[8681,8683])
    def test_branch(self):
        v=board(1,'B01')['nets']['$1N1391']
        a=verify(v,'C11.2','U11.3',[5353,5354,5478,5479])
        self.assertEqual(a['planarMil'],185.31727);self.assertGreater(v['length'],a['planarMil'])
        self.assertEqual([p[3]for p in a['steps']],[15,15,10,10])
    def test_free_pads(self):
        v=board(2,'B04')['nets']
        for name,begin,end,rows,d in [('SCL','U29.16','@e861.27',[55919,55920,55921,55914,55915,55912,55913],1090.56612),('SDA','U29.17','@e864.31',[55917,55996,55995,55994],808.30719)]:
            self.assertEqual(verify(v[name],begin,end,rows)['planarMil'],d)
            self.assertEqual(verify(v[name],end,begin,rows[::-1])['planarMil'],d)
    def test_offset_and_copper(self):
        v=board(20005,'B01')['nets']
        for name,rows in [('GND',[4884]),('3V3',[4895,4896])]:
            p=next(p for p in v[name]['pads']if p[1]=='C19')
            self.assertEqual(p[8],[]);self.assertEqual(p[9],rows)
        g=board(6,'B01')['nets']['GND']
        self.assertEqual((len(g['tracks']),len(g['vias'])),(4,64))
        self.assertEqual([a[0]for a in g['areas']if a[1]=='POUR'],[9040,9043])
    def test_cli(self):
        for seq,rc in [('4670 5482 4668 4426 4666',0),('4670 5482 4668 4666',2)]:
            r=subprocess.run([sys.executable,'-B','-X','utf8',str(Path(__file__).with_name('route.py')),'verify','20005','B01','NRST','--ends','SW1.2','R14.1','--rows',*seq.split()],capture_output=True)
            self.assertEqual(r.returncode,rc,r.stderr)
            if rc:self.assertIn(b'STOP',r.stderr)
    def test_docs(self):
        self.assertEqual(len(read(L5/'图册索引.json')),3496)
        self.assertEqual(len(re.findall('^## ',(L5/'分类练习.md').read_text('utf8'),re.M)),22)
        for f in L5.rglob('*.md'):
            for url in re.findall(r'(?<!\\)\]\(([^)]+)\)',f.read_text('utf8')):
                self.assertTrue((f.parent/unquote(url.split('#')[0])).exists(),(f,url))
if __name__=='__main__':unittest.main(verbosity=2)
