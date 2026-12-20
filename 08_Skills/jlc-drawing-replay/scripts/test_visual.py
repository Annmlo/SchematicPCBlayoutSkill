import unittest,subprocess
from visual_cards import *
class VisualTests(unittest.TestCase):
    def test_all(self):
        cat=read(OUT/'目录.json');log=read(L6/'重读清单.json')
        self.assertEqual({a['no']:a['sourceSHA'] for a in cat if a['state']!='MISSING'},{a['no']:a['sourceSHA']for a in log if a['state']=='READ'})
        self.assertEqual({a['no'] for a in log if a['state']=='MISSING'},{10001,10008})
        sums=Counter();cmds=0
        for a in cat:
            if a['state']=='MISSING':continue
            n=a['no'];src=load(n);v=read(f6(n));m=read(mfile(n));view=read(L6/'图册数据'/f'{n:03}.json')
            self.assertTrue((L6/'逐工程'/v['group']/f'{n:03}.md').is_file())
            html=(L6/'图册'/f'{n:03}.html').read_text('utf8')
            self.assertIn('const v='+js(view)+',',html)
            self.assertEqual(html.count('</script>'),1)
            for x in (v,m):self.assertEqual((src['uid'],src['sourceSHA']),(x['uid'],x['sourceSHA']))
            self.assertEqual({(p['code'],p['sha256'],p['uuid']) for p in src['docs'] if p['type'] in ('SCH_PAGE','PCB')},{(d['code'],d['sha256'],d['uuid']) for d in v['docs']})
            for d,r,u in zip(v['docs'],m['docs'],view['docs'],strict=True):
                self.assertEqual(d['code'],u['code']);self.assertEqual(d['uuid'],r['uuid'])
                ids={t['line']for t in d['labels']if t['show'] and t['placed'] and caption(t).strip()}
                self.assertEqual(ids,{t['line'] for t in u['labels']})
                self.assertEqual(len(ids),r['count']);sums[d['code'][0]]+=len(ids)
                self.assertTrue(set(map(int,r['near']))<=ids)
                g=pick(r)
                if g:
                    z=check(d,g['rows'][:4],g['axis']);self.assertEqual(z['gaps'],g['gaps'][:3]);cmds+=1
        print('exercises',cmds);self.assertEqual(sums,Counter(S=140668,B=31405))
    def test_strict(self):
        d,m=fetch(20004,'S01')
        self.assertEqual(check(d,[29277,29345,29344,29275],'y',True)['gaps'],[105]*3)
        self.assertEqual(m['near']['29277']['分区线'],[15,29424])
    def test_gap(self):
        d,m=fetch(20005,'B01');rows=[6046,6048,6052,6056,6073]
        self.assertEqual(check(d,rows,'y')['gaps'][-1],698.5129)
        with self.assertRaises(ValueError):check(d,rows,'y',True)
        with self.assertRaises(ValueError):check(d,rows,'x')
    def test_hidden(self):
        d,m=fetch(6,'B01');self.assertEqual(m['count'],3)
        self.assertNotIn('9234',m['near'])
        with self.assertRaises(ValueError):check(d,[9234,9218,9219],'y')
    def test_layer(self):
        d,m=fetch(6,'B01')
        with self.assertRaisesRegex(ValueError,'不同层'):check(d,[9218,9219,9220],'x')
    def test_rows(self):
        d,m=fetch(6,'S01')
        for rows in [[7394,7394,7405],[7394,7405,900000]]:
            with self.assertRaises(ValueError):check(d,rows,'y')
    def test_angle(self):
        self.assertEqual(angle6({'angle':720}),0)
        self.assertIsNone(angle6({'rotation':None}))
    def test_missing(self):
        for n,c in [(10001,'S01'),(79,'B01'),(4,'B09')]:
            with self.assertRaises(ValueError):fetch(n,c)
    def test_cli(self):
        res=subprocess.run([sys.executable,'-B','-X','utf8',str(Path(__file__).with_name('visual.py')),'check','6','S01','7668','7670','7672','--axis','y','--equal'],capture_output=True)
        self.assertEqual(res.returncode,2);self.assertIn(b'STOP',res.stdout)
if __name__=='__main__':unittest.main(verbosity=2)
