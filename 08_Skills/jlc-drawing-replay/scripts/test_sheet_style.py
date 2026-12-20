"""独立离线试验，不连接 EDA。"""
import json, csv, unittest
from copy import deepcopy
import sheet_plan as plan
from sheet_plan import EX, FC, ROOT, read, f103, validate, native, pack
from net_guard import compare
from header_check import scan, mapping, clearance
from style_source import measure
from replay import load

def snapshot(name):
    return read(FC/'核验资料'/(name+'.json'))

class Geometry(unittest.TestCase):
    def setUp(self):
        self.p=f103()
        self.b=self.p['pages'][0]['modules']
    def test_papers_and_stamp(self):
        for paper in ('A4','A3'):
            p=read(EX/('F103_'+paper)/'分区.json')
            self.assertEqual(validate(p),9)
            self.assertEqual(p['format'],paper)
            self.assertEqual(sum(len(v['bounds']) for v in p['pages'][0]['modules']),10)
            self.assertEqual(len(p['inventory']),9)
        self.b[-1]['box'][2]=950
        with self.assertRaisesRegex(ValueError,'图签'):validate(self.p)
    def test_title_wrong_corner(self):
        self.b[0]['anchor']=[145,860]
        with self.assertRaisesRegex(ValueError,'左上'):validate(self.p)
    def test_overlap(self):
        self.b[0]['box'][2]=365
        with self.assertRaisesRegex(ValueError,'重叠'):validate(self.p)
    def test_giant_title(self):
        self.b[0]['title']='电源输入及供电保护和高压接口功能说明'*3
        with self.assertRaisesRegex(ValueError,'估宽'):validate(self.p)
    def test_title_content_collision(self):
        self.b[0]['bounds']=[[50,1130,100,1050]]
        with self.assertRaisesRegex(ValueError,'标题带'):validate(self.p)
    def test_empty(self):
        self.p['pages']=[]
        with self.assertRaises(ValueError):validate(self.p)
    def test_missing_block(self):
        self.b.pop()
        with self.assertRaisesRegex(ValueError,'清单'):validate(self.p)
    def test_out_of_sheet(self):
        self.b[-1]['box'][3]=-1
        with self.assertRaisesRegex(ValueError,'越界'):validate(self.p)
    def test_plan_minimum_split(self):
        self.p['pages'].append(dict(id='P2',title='不该另开一页',modules=[self.b.pop()]))
        with self.assertRaisesRegex(ValueError,'最小系统'):validate(self.p)
    def test_plan_complex(self):
        p=pack(read(EX/'多页输入.json'))
        self.assertEqual(validate(p),4)
        p['core'].append('rs')
        with self.assertRaisesRegex(ValueError,'被拆页'):validate(p)
    def test_unrecorded_crossing(self):
        p=read(EX/'多页输入.json')
        del p['links'][1]['direction']
        with self.assertRaisesRegex(ValueError,'跨页'):pack(p)
    def test_no_fake_shrink(self):
        q=read(EX/'简单单页输入.json')
        q['pages'][0]['rows'][0][0][2]=5000
        with self.assertRaisesRegex(ValueError,'需宽'):pack(q)
    def test_guard_path(self):
        with self.assertRaisesRegex(ValueError,'工作区'):plan.local(ROOT.parent/'other.json')

class Native(unittest.TestCase):
    def setUp(self):
        # 固定一对独立数值，不以待测的排版程序生成回读。
        self.p=dict(schema=1,format='A3',board='M',kind='minimum',size=[1655,1170],stamp=[943,190,1645,10],
                    gap=10,margin=20,core=['in'],projectId='x',pages=[dict(id='P1',uuid='y',title='练习',
                    modules=[dict(id='in',title='供电',box=[20,1150,345,850],anchor=[35,1120])])])
        self.s={'doc':dict(documentType=1,parentProjectUuid='x',uuid='y'),'rect':[dict(primitiveId='R',topLeftX=20,topLeftY=1150,
                width=325,height=300,color='#000000',fillColor=None,cornerRadius=0,rotation=0)],
                'texts':[dict(primitiveId='T',x=35,y=1120,content='供电',fontSize=20,textColor='#000080',
                              bold=True,italic=False,underLine=False,alignMode=3,rotation=0)]}
    def test_good(self):self.assertEqual(native(self.p,'P1',self.s),1)
    def test_wrong_source(self):
        self.s['doc']['uuid']='reference'
        with self.assertRaisesRegex(ValueError,'ID'):native(self.p,'P1',self.s)
    def test_green(self):
        self.s['rect'][0]['color']='#00FF00'
        with self.assertRaisesRegex(ValueError,'黑色'):native(self.p,'P1',self.s)
    def test_filled(self):
        self.s['rect'][0]['fillColor']='#ffffff'
        with self.assertRaisesRegex(ValueError,'无填充'):native(self.p,'P1',self.s)
    def test_heading(self):
        self.s['texts'][0]['bold']=False
        with self.assertRaisesRegex(ValueError,'标题样式'):native(self.p,'P1',self.s)
    def test_extra_caption(self):
        self.s['texts'].append(dict(self.s['texts'][0],primitiveId='extra',x=100,content='可选说明'))
        with self.assertRaisesRegex(ValueError,'未解释'):native(self.p,'P1',self.s)
        self.p['pages'][0]['otherPrimitives']={'extra':'说明，人工已复查'}
        self.assertEqual(native(self.p,'P1',self.s),1)
    def test_missing_title(self):
        self.s['texts']=[]
        with self.assertRaisesRegex(ValueError,'标题内容'):native(self.p,'P1',self.s)

@unittest.skipUnless((EX/'样板实测.json').is_file(), '需完整档案和样板量测')
class RealEvidence(unittest.TestCase):
    def test_full_sample(self):
        d=load(20004)
        expected=read(EX/'样板实测.json')
        for i,(pg,pcb,qty) in enumerate([('S01','B01',26),('S02','B05',28)]):
            r=measure(d,pg,pcb)
            self.assertEqual((r['headings'],len(r['filled']),len(r['inner'])),(qty,4,2))
            self.assertEqual(r['sheet']['title'],'Sheet-Symbol_C')
            self.assertEqual(json.loads(json.dumps(r)),expected['samples'][i])
    def test_wrong_board(self):
        with self.assertRaisesRegex(ValueError,'板组'):measure(load(20004),'S02','B01')
    def test_board_and_versions(self):
        data=read(EX/'样板实测.json')
        self.assertEqual(len({p['boardId'] for p in data['samples']}),2)
        big=data['examples']['11']
        self.assertEqual((len(big),len({p['board']for p in big})),(33,1))

@unittest.skipUnless((FC/'核验资料/在线重开回读.json').is_file(), '需本地工程回读快照')
class PinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=snapshot('在线重开回读')
        cls.coord=snapshot('复排脚位')['v']
        with (EX/'F103预期引出.csv').open(encoding='utf-8-sig',newline='')as f:cls.ref=list(csv.DictReader(f))
    def setUp(self):
        self.s=deepcopy(self.base);self.c=deepcopy(self.coord)
    def runrows(self):return scan(self.s,self.c,'J1','J2')
    def test_48(self):
        rows=self.runrows()
        self.assertEqual(mapping(self.s,rows,'U1',self.ref),48)
        self.assertEqual(clearance(self.s,rows,'GND',10,10),10)
    def test_earlier_touch(self):
        self.s=snapshot('复排待保存')
        with self.assertRaisesRegex(ValueError,'地横杠'):clearance(self.s,self.runrows(),'GND',10,10)
    def test_numeric_noise(self):
        self.c['J2']['pins'][3][2]-=1e-12
        self.assertEqual(len(self.runrows()),48)
    def test_shift_one_row(self):
        self.c['J2']['pins'][1][2]+=10
        with self.assertRaises(ValueError):self.runrows()
    def test_bad_orientation(self):
        x=self.c['J1']['pins']
        x[0][0],x[-1][0]=x[-1][0],x[0][0]
        with self.assertRaisesRegex(ValueError,'第 1 脚'):self.runrows()
    def test_same_count_but_swapped(self):
        t=deepcopy(self.ref);t[9]['pin'],t[10]['pin']=t[10]['pin'],t[9]['pin']
        with self.assertRaisesRegex(ValueError,'对应错误'):mapping(self.s,self.runrows(),'U1',t)
    def test_missing_pin(self):
        with self.assertRaisesRegex(ValueError,'完整'):mapping(self.s,self.runrows(),'U1',self.ref[:-1])

@unittest.skipUnless((FC/'核验资料/在线重开回读.json').is_file(), '需本地工程回读快照')
class NetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=snapshot('保存前检查')
        cls.c=snapshot('在线重开回读')
    def setUp(self):self.b=deepcopy(self.c)
    def reject(self):
        with self.assertRaises((KeyError,ValueError)):compare(self.a,self.b)
    def test_readback(self):
        r=compare(self.a,self.b)
        self.assertEqual((r['components'],r['pins'],r['networks'],r['ncMarkers'],r['drc']),(29,167,44,6,0))
    def test_old_names(self):
        old=snapshot('重排基线')
        with self.assertRaises(ValueError):compare(old,self.b)
        allow=read(EX/'仅F103旧稿改名记录.json')
        self.assertEqual(len(compare(old,self.b,allow)['changes']),32)
        allow.pop('$1N468')
        with self.assertRaises(ValueError):compare(old,self.b,allow)
    def test_named_net(self):
        for c in self.b['net']['components'].values():
            for p in c['pinInfoMap'].values():
                if p['net']=='SWDIO':p['net']='DATA'
        with self.assertRaisesRegex(ValueError,'原命名网'):compare(self.a,self.b,{'SWDIO':'DATA'})
    def test_swapped(self):
        pp=self.b['net']['components']['gge2']['pinInfoMap']
        pp['10']['net'],pp['11']['net']=pp['11']['net'],pp['10']['net']
        self.reject()
    def test_different_value(self):
        self.b['net']['components']['gge4']['props']['Value']='1nF'
        self.reject()
    def test_delete_nc_marker(self):
        self.b['source']=self.b['source'].replace('NO_CONNECT','REPLACED',1)
        self.reject()
    def test_modified_rule(self):
        self.b['net']['designRule']['netRule']['GND']['ruleMap']['TrackPhysics']='other'
        self.reject()
    def test_missing_report(self):
        self.b['drc']=None
        self.reject()
    def test_pending(self):
        self.b['status']['value']['pendingDocs']=['busy']
        self.reject()
    def test_wrong_doc(self):
        self.b['doc']['uuid']='different'
        self.reject()
    def test_no_objects(self):
        self.b['net']['components']={}
        self.reject()

    def test_incomplete_rules(self):
        del self.b['net']['designRule']
        a=deepcopy(self.a);del a['net']['designRule']
        with self.assertRaisesRegex(ValueError,'缺少网络规则'):compare(a,self.b)
    def test_mismatched_name_sets(self):
        self.b['net']['components']['gge1']['props']['Designator']='U9'
        self.reject()

import label_review as lr
class Labels(unittest.TestCase):
    @unittest.skipUnless((FC/'核验资料/在线重开回读.json').is_file(), '需本地工程回读快照')
    def test_real_catalog(self):
        a=snapshot('在线重开回读')
        result=lr.build(a,['3V3','5V','GND'])
        self.assertEqual((result['ordinaryPower'],result['visibleSignals'],result['unknown']),(0,87,[]))
        self.assertEqual(len(set(r['net'] for r in result['items'])),39)
        self.assertEqual(lr.worklist(result),read(EX/'F103信号标签待核示例.json'))
        with self.assertRaisesRegex(ValueError,'端点未核'):lr.review(result,lr.worklist(result))
        target=result['items'][0]['id']
        lines=a['source'].splitlines()
        for j,line in enumerate(lines):
            if target in line and '"valueVisible":true' in line:
                lines[j]=line.replace('"valueVisible":true','"valueVisible":false')
        a['source']='\n'.join(lines)
        hidden=lr.build(a,['3V3','5V','GND'])
        self.assertEqual(hidden['visibleSignals'],86)
        with self.assertRaisesRegex(ValueError,'隐藏属性'):lr.review(hidden,lr.worklist(hidden))
    @unittest.skipUnless((FC/'核验资料/在线重开回读.json').is_file(), '需本地工程回读快照')
    def test_missing_rail(self):
        with self.assertRaisesRegex(ValueError,'电源地清单'):lr.build(snapshot('在线重开回读'),['GND'])
    def setUp(self):
        self.s=dict(items=[dict(id='i',wire='a',net='clk',physicalPins=['A.1','B.1'],status='待举证')],ordinaryPower=0,unknown=[])
        self.raw={'w':[dict(primitiveId='b',line=[25,0,25,100],net='d1'),dict(primitiveId='c',line=[50,0,50,100],net='d2')]}
        self.log=lr.worklist(deepcopy(self.s))
        self.row=self.log['review']['i']
        self.row.update(local='A.1',remote='B.1',attempts=['直连穿 U3','转向后仍需绕 U3'],obstruction='U3',
              detour=[[0,0],[0,30],[90,30],[90,0]],crossings=[dict(wire='b',at=[25,30]),dict(wire='c',at=[50,30])],evidence='试排图')
    def test_pair(self):
        self.assertEqual(lr.review(self.s,self.log),1)
        lr.geom(self.raw,self.s,self.log)
    def test_one_crossing(self):
        self.row['crossings'].pop()
        with self.assertRaisesRegex(ValueError,'两条'):lr.review(self.s,self.log)
    def test_endtouch(self):
        self.row['crossings'][0]['at']=[25,0]
        with self.assertRaisesRegex(ValueError,'交叉处'):lr.geom(self.raw,self.s,self.log)
    def test_rename(self):
        self.log['items'][0]['net']='PA0'
        with self.assertRaisesRegex(ValueError,'版本'):lr.review(self.s,self.log)
    def test_missing_id(self):
        del self.log['review']['i']
        with self.assertRaisesRegex(ValueError,'清单'):lr.review(self.s,self.log)
    def test_plain_power(self):
        self.s['ordinaryPower']=1
        self.log['ordinaryPower']=1
        with self.assertRaisesRegex(ValueError,'电源地'):lr.review(self.s,self.log)

if __name__=='__main__':unittest.main(verbosity=2)
