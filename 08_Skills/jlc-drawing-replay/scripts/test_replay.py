"""离线回归。对照已知图元，不依赖在线账户。"""
import unittest,io,tempfile,contextlib
from types import SimpleNamespace as NS
from model import *
import replay,study
from urllib.parse import unquote
class StudyTests(unittest.TestCase):
    def test_catalog_and_reports(self):
        cat=read(OUT/'目录.json')
        reports={x['no']:x for x in read(OUT/'全量复现核验.json')}
        self.assertEqual(len({e['uid'] for e in cat}),len(cat))
        self.assertEqual({e['no'] for e in cat},set(reports))
        self.assertGreaterEqual(len(cat),254)
        for x in cat:
            n=x['no'];r=reports[n]
            if x['state']=='MISSING':
                self.assertEqual(r['state'],'MISSING')
                with self.assertRaises(ValueError):replay.load(n)
                continue
            self.assertEqual(r['state'],'PASS')
            d=replay.load(n)
            self.assertEqual(d['sourceSHA'],r['sourceSHA'])
            self.assertEqual(d['records'],sum(v['last']+1-v['first'] for v in d['docs']))
            self.assertEqual(d['records'],sum(sum(v['counts'].values()) for v in d['docs']))
            self.assertEqual(len(d['docs']),len({q['code'] for q in d['docs']}))
            self.assertTrue((OUT/'逐页研读'/x['group']/f'{n:03}.md').is_file())
        for link in re.findall(r'\]\(([^)]+)\)',(OUT/'研读目录.md').read_text('utf8')):
            self.assertTrue((OUT/unquote(link)).is_file(),link)
    def test_page_ids(self):
        for p in LIB.glob('*/*/图面数据.json'):
            no=int(p.parent.name.split('_')[0])
            if not path(no).exists():continue
            old=read(p);d=read(path(no))
            self.assertEqual(old['uuid'],d['uid'])
            for pcb,pre in ((False,'S'),(True,'B')):
                for j,q in enumerate([v for v in old['docs'] if v['pcb']==pcb],1):
                    self.assertEqual(study.doc(d,pre+str(j).zfill(2))['uuid'],q['doc'])
    def test_pairs(self):
        with contextlib.redirect_stdout(io.StringIO()):
            d=replay.load(4)
            study.pair(d,NS(sch='S01',board='B02',ref='R3'))
            with self.assertRaisesRegex(ValueError,'板组'):study.pair(d,NS(sch='S01',board='B01',ref='R3'))
            with self.assertRaisesRegex(ValueError,'非一对一'):study.pair(replay.load(10003),NS(sch='S02',board='B01',ref='U2'))
    def test_attributes_and_shift(self):
        d=replay.load(6);old=study.BASE
        with tempfile.TemporaryDirectory(dir=TEMP) as t,contextlib.redirect_stdout(io.StringIO()):
            study.BASE=type(TEMP)(t)
            try:
                a=NS(no=6,code='S01',ref='C27',net=None,id=None,layer=None,kind=None,history=False,preview=0)
                study.detail(d,a)
                data=read(next(study.BASE.glob('*/明细.json')))
                x=data['instances'][0]
                self.assertEqual(x['deviceDefaults']['Value'],'22uF')
                self.assertNotEqual(x['deviceDefaults']['Footprint'],x['attributes']['Footprint'])
                self.assertEqual(x['libraryUse']['Footprint'][1],'C0805-NEW')
                study.shift(d,NS(no=6,code='S01',x=100,y=-200,refs=['C27','C28','C29']))
                steps=read(next(study.BASE.glob('*/位置草案.json')))['steps']
                self.assertEqual([x['target'] for x in steps],[[100,-200],[120,-200],[140,-200]])
                self.assertEqual({v['key']:v['target'] for v in steps[0]['text']},{'Designator':[100,-205],'Value':[100,-185]})
            finally:study.BASE=old
    def test_pad_domains_and_wires(self):
        d=replay.load(10003)
        with zipfile.ZipFile(rawpath(d)) as z:
            q=study.doc(d,'B01')
            a,b,p=lookup(active(selected(z,q)))
            domains={r[0]:sorted(v[-1] for v in p[r[1]]) for r in q['measure']['parts'] if r[0] in ('C5','C6','C79')}
            self.assertEqual(domains,{'C5':['DGND','VCAP1'],'C6':['DGND','VCAP2'],'C79':['DGND','VDD2']})
        d=replay.load(6)
        with zipfile.ZipFile(rawpath(d)) as z:
            q=study.doc(d,'S01');r=active(selected(z,q))
            for gid in ('e43519','e43533'):
                matches=study.group_records(r,NS(id=gid,ref=None,net=None,layer=None,kind='LINE'))[0]
                self.assertEqual(len(matches),8)
    def test_footprint_edge(self):
        d=replay.load(171);old=study.BASE
        with tempfile.TemporaryDirectory(dir=TEMP) as t,contextlib.redirect_stdout(io.StringIO()):
            study.BASE=type(TEMP)(t)
            try:
                a=NS(no=171,code='B01',x=600,y=-300,refs=['SW'+str(i) for i in range(1,7)])
                with self.assertRaisesRegex(ValueError,'越出原板'):study.shift(d,a)
                data=read(next(study.BASE.glob('*/位置草案.json')))
                self.assertEqual(data['state'],'REJECT')
                self.assertEqual([r['centerOverrun'] for r in data['edge']['results']],[75,75,75,0,0,0])
                a.x=492.126;a.y=-492.126
                study.shift(d,a)
                self.assertIn('PARTIAL',[read(p)['edge']['state'] for p in study.BASE.glob('*/位置草案.json')])
            finally:study.BASE=old
    def test_bank_guard(self):
        with contextlib.redirect_stdout(io.StringIO()):
            a=NS(sch='S01',board='B01',refs=['C'+str(i) for i in range(27,36)])
            self.assertEqual(len(study.bank(replay.load(6),a)),1)
            b=NS(sch='S02',board='B01',refs=['C5','C6','C79'])
            with self.assertRaisesRegex(ValueError,'映射不同'):study.bank(replay.load(10003),b)
    def test_net_filter(self):
        d=replay.load(2)
        with zipfile.ZipFile(rawpath(d)) as z:
            q=study.doc(d,'B04');r=active(selected(z,q));edges=[]
            for net in ('SCL','SDA'):
                rows=study.group_records(r,NS(id=None,ref=None,net=net,layer=1,kind='LINE'))[0]
                self.assertTrue(all(v['netName']==net for k,h,v in rows))
                line=max((v for k,h,v in rows if direction(v)[0]=='横'),key=lambda v:direction(v)[1])
                edges.append((line['startY'],line['width']))
            self.assertEqual(edges,[(1194.8795,13.7795),(1214.8795,14.1732)])
    def test_raw_tape_and_detect_change(self):
        src=replay.load(6)
        raw=io.StringIO();buf=io.BytesIO()
        result=replay.reconstruct(src,buf,raw)
        self.assertEqual(result['state'],'PASS')
        self.assertEqual(len(raw.getvalue().split('\n'))-1,9562)
        changed=io.BytesIO()
        with zipfile.ZipFile(buf) as z,zipfile.ZipFile(changed,'w') as w:
            for name in z.namelist():
                payload=z.read(name)
                if name.endswith('.epru'):
                    doc=study.doc(src,'S01');k=doc['offset'];payload=payload[:k]+payload[k:].replace(b'"C27"',b'"C97"',1)
                w.writestr(name,payload)
        with self.assertRaisesRegex(ValueError,'S01.*ATTR'):replay.verify(src,changed)
    def test_no_ref_is_not_missing(self):
        self.assertEqual(replay.load(79)['counts'].get('PCB',0),0)
        for no in (16,161):
            self.assertEqual(study.doc(replay.load(no),'S01')['measure']['parts'],[])
if __name__=='__main__':unittest.main(verbosity=2)
