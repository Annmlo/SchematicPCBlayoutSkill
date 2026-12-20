import unittest
from unittest.mock import patch
from urllib.parse import unquote
from audit_cards import *
class ReviewTests(unittest.TestCase):
    def test_archive_coverage(self):
        cat=read(OUT/'目录.json');original=read(L7/'重读清单.json');tests=Counter();total=Counter()
        self.assertEqual({v['no']for v in cat},{v['no']for v in original['entries']})
        for a in cat:
            n=a['no']
            if a['state']=='MISSING':continue
            x=load(n);r=read(result7(n));e=read(exercises(n));w=read(L7/'待查'/f'{n:03}.json')
            for p in (r,e,w):self.assertEqual((p['no'],p['uid'],p['sourceSHA']),(n,x['uid'],x['sourceSHA']))
            self.assertEqual({(p['code'],p['uuid'],p['sha256']) for p in x['docs']if p['type']in DESIGN},{(p['code'],p['uuid'],p['sha256']) for p in r['docs']})
            self.assertTrue((L7/'逐工程'/a['group']/f'{n:03}.md').exists())
            self.assertEqual({z['uuid']for z in w['boards']},{p['uuid']for p in x['docs']if p['type']=='PCB'})
            baseline={d['code']:d for d in r['docs']}
            for d in e['docs']:
                self.assertEqual(d['retest'],'MATCH_BASELINE')
                q=baseline[d['code']];self.assertEqual(q['uuid'],d['uuid'])
                for t in d['tests']:
                    tests[t['check']]+=1
                    self.assertIn(t['line'],d['detected'][t['check']])
                    self.assertNotEqual(t['correct'],t['wrong'])
                    self.assertTrue(q['first']<=t['line']<=q['last'])
            for d in r['docs']:
                for p in d['checks']:
                    self.assertEqual(p['expected'],p['actual']);self.assertFalse(p['rows'])
                    total[p['state']]+=1
                    self.assertEqual(p['state']=='PASS',p['expected']>0)
        self.assertEqual(tests,Counter(read(L7/'汇总.json')['drills']))
        self.assertEqual(sum(tests.values()),6071);self.assertEqual(total,Counter(original['stats']))
    def test_compare(self):
        for a,b in [([[1,'GND']],[[1,'VDD']]),([[1,1]],[]),([],[[1,1]]),([[1,2]],[[2,2]])]:
            self.assertEqual(compare('t',a,b)['state'],'FAIL')
        self.assertEqual(compare('t',[],[],'UNKNOWN')['state'],'UNKNOWN')
        with self.assertRaises(ValueError):compare('t',[[1],[1]],[])
    def test_missing(self):
        for n,c in [(10001,None),(10008,None),(79,None),(4,'B99')]:
            with self.assertRaises(ValueError):fetch7(n,c)
    def test_stale(self):
        x=load(6)
        for key in ('board','uuid','sha256','code'):
            a=read(scene(6));a['pages'][0][key]='other'
            with patch('audit_scan.read',return_value=a),self.assertRaises(ValueError):join7(x,scene)
        a=read(scene(6));a['sourceSHA']='stale'
        with patch('audit_scan.read',return_value=a),self.assertRaises(ValueError):join7(x,scene)
    def test_known(self):
        d,e=fetch7(6,'B01');self.assertEqual(d['notes']['hiddenRef'],42)
        self.assertEqual(d['notes']['unresolved'],4)
        self.assertIn(9234,e['detected']['6-TEXT'])
        d,_=fetch7(3,'B01');self.assertEqual(d['notes']['examples']['CONFLICT']['line'],14177)
    def test_reverify(self):
        for args,rc,msg in [('row 6 B01 9234',0,'Designator'),('row 6 S01 9234',2,'STOP'),('drill 6 B01 6-TEXT',0,'MATCH_BASELINE'),('recheck 6',0,'ARCHIVE_COMPARISON_ONLY'),('recheck 3',2,'UNKNOWN'),('drill 6 B01 2-SEG',2,'STOP')]:
            p=subprocess.run([sys.executable,'-B','-X','utf8',str(Path(__file__).with_name('audit.py')),*args.split()],capture_output=True,encoding='utf8')
            self.assertEqual(p.returncode,rc,p.stderr);self.assertIn(msg,p.stdout+p.stderr)
    def test_six(self):
        self.assertEqual(len(run_cases()),6)
    def test_links(self):
        for path in L7.rglob('*.md'):
            for link in re.findall(r'(?<!\\)\]\(([^)]+)\)',path.read_text('utf-8-sig')):
                self.assertTrue((path.parent/unquote(link)).is_file(),(path,link))
        self.assertEqual((L7/'纠错练习.html').read_text('utf8').count('</script>'),1)
        self.assertEqual((L7/'分类练习.md').read_text('utf8').count('层　['),132)
    def test_unresolved(self):
        d=read(L7/'汇总.json')
        self.assertEqual(d['objects']['4-COVER'],d['objects']['4-PIN']+d['stats']['待定位'])
        self.assertEqual(d['stats']['UNKNOWN'],44);self.assertEqual(d['pins']['CONFLICT'],3718)
if __name__=='__main__':unittest.main(verbosity=2)
