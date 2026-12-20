from place_cards import *
import unittest,subprocess
from urllib.parse import unquote
class TestPlacement(unittest.TestCase):
    def test_scope(self):
        cat=read(OUT/'目录.json');snap=read(L4/'前台核对.json')
        self.assertEqual(snap['tree'],read(LIB/'归档记录/分类回读.json'))
        self.assertEqual({i:g for g,(_,ids)in snap['tree'].items()for i in ids},{x['uid']:x['group']for x in cat})
        self.assertEqual([x['no'] for x in cat if x['state']=='MISSING'],[10001,10008])
    def test_corpus(self):
        totals=Counter();seen=0
        for d in read(L4/'重读清单.json'):
            if d['state']=='MISSING':continue
            n=d['no'];src=load(n);v=read(data(n));seen+=1
            self.assertEqual(v['sourceSHA'],src['sourceSHA']);self.assertEqual(v['stats'],d['stats']);totals.update(d['stats'])
            self.assertTrue((L4/'逐工程'/v['group']/f'{n:03}.md').exists())
            originals=[x for x in src['docs']if x['type']=='PCB']
            self.assertEqual(len(originals),len(v['boards']))
            for b,q in zip(v['boards'],originals):
                self.assertEqual((b['uuid'],b['board'],b['sha256']),(q['uuid'],q['board'],q['sha256']))
                self.assertEqual(len(b['objects']),q['active'].get('COMPONENT',0))
                for a in b['objects'].values():
                    for c in a['comparisons']:
                        self.assertFalse(a['locked'])
                        peer=b['objects'][c['peer']]
                        for i,net,j,d0,d1,row in c['pairs']:
                            p=pin(a,i);r=pin(peer,j)
                            self.assertEqual((p['net'],r['net'],r['row']),(net,net,row))
                            self.assertAlmostEqual(math.hypot(*(x-y for x,y in zip(p['at'],r['at']))),d0,3)
                            self.assertAlmostEqual(math.hypot(2*a['x']-p['at'][0]-r['at'][0],2*a['y']-p['at'][1]-r['at'][1]),d1,3)
        self.assertEqual((seen,totals['records'],totals['boards'],totals['refs'],totals['located']),(252,7630818,464,49030,133460))
    def test_pose(self):
        b=board(20005,'B01');c=one(b,'C19');to=['U1.24','U1.23']
        self.assertEqual(pin(c,'2')['at'],[910,467.96])
        p=pairs(b,c,to)
        self.assertEqual(p,pairs(b,c,to,[910,485,90]))
        self.assertEqual([r['deltaMil'] for r in p['pairs']],[-6.5976,24.5927])
        self.assertEqual(c['peerCount'],2)
    def test_feedback(self):
        b=board(1,'B01')
        self.assertEqual([p['trialMil']for p in pairs(b,one(b,'C10'),['U5.1','U5.4'])['pairs']],[214.4837,211.5213])
        a=one(b,'C11')
        self.assertNotIn('peerCount',a)
        self.assertEqual([len(c['pairs'])for c in a['comparisons']],[1,1])
        self.assertEqual([p['originalMil']for p in pairs(b,a,['U5.1','U11.3'])['pairs']],[560.2705,173.4524])
    def test_refusals(self):
        for n,c,to in [(20005,'X5',['U1.3','U1.4']),(10003,'C5',['C6.1','C6.2']),(20005,'C19',['U1.24','U1.36']),(171,'SW2',['U1.1','U1.2'])]:
            b=board(n,'B01')
            with self.assertRaises(ValueError):pairs(b,one(b,c),to)
        with self.assertRaises(ValueError):board(10001,'B01')
    def test_commands(self):
        for cmd,rc in [('compare 20005 B01 C19 --to U1.24 U1.23',0),('compare 20005 B01 C19 --to U1.24 U1.23 --pose 8100 500 270',2),('compare 10003 B01 C5 --to C6.1 C6.2',2),('compare 20005 B01 X5 --to U1.3 U1.4',2)]:
            r=subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'place.py'),*cmd.split()],capture_output=True)
            self.assertEqual(r.returncode,rc,r.stderr)
            if rc:self.assertIn(b'STOP',r.stderr)
    def test_samples(self):
        rows=read(L4/'对照索引.json');s=[r for r in rows if r[9]]
        self.assertEqual((len(rows),len(s),len({r[0]for r in s})),(14694,2751,165))
        self.assertEqual(sum(r[8]=='一增一减'for r in s),1974)
        self.assertEqual(len(read(L4/'汇总.json')['groups']),22)
        self.assertIn(js(rows),(L4/'朝向对照.html').read_text('utf8'))
    def test_links(self):
        for p in L4.rglob('*.md'):
            for url in re.findall(r'(?<!\\)\]\(([^)]+)\)',p.read_text('utf8')):
                self.assertTrue((p.parent/unquote(url.split('#')[0])).exists(),(p,url))
if __name__=='__main__':unittest.main(verbosity=2)
