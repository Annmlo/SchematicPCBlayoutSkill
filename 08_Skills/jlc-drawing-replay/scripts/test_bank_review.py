import unittest
from bank_review import *

CASE = ROOT/'10_设计范例/STM32F103C8T6_P1优化'
REFS = 'C6 C7 C8 C9 C10 C11'.split()


class BankTests(unittest.TestCase):
    def setUp(self):
        self.old=json.loads(read_file(CASE/'修改前.json'))
        self.new=json.loads(read_file(CASE/'重开复验.json'))
        self.uid,self.r=parse_page(read_file(CASE/'P1_Review/sch/Schematic1/P1.esch2'))

    def run_bank(self):
        return inspect(self.uid,self.r,self.new,REFS)

    def test_old(self):
        page=parse_page(read_file(CASE/'原始快照/sch/Schematic1/P1.esch2'))
        report=inspect(*page,self.old,REFS,True)
        self.assertEqual(report['displayReview'],[f'C{i} 容值' for i in range(6,11)])
        with self.assertRaisesRegex(ValueError,'显示复核'):
            inspect(*page,self.old,REFS)

    def test_new(self):
        check_exports(self.old,self.new)
        result=self.run_bank()
        self.assertEqual(result['status'],'STRUCTURE_ONLY')
        self.assertEqual(result['nativeIssues'],1)
        self.assertEqual(result['rendering'],'UNKNOWN')

    def test_domain(self):
        self.new['net']['components']['gge3']['pinInfoMap']['1']['net']='VDDA'
        with self.assertRaisesRegex(ValueError,'网络域'):
            self.run_bank()
        with self.assertRaisesRegex(ValueError,'逐脚网络变化'):
            check_exports(self.old,self.new)

    def test_missing_branch(self):
        row=next(k for k,v in self.r.items() if k[0]=='LINE' and v['startX']==v['endX']==655 and v['startY']==625)
        del self.r[row]
        with self.assertRaisesRegex(ValueError,'3V3 母线'):
            self.run_bank()

    def test_hidden(self):
        a=next(v for (t,k),v in self.r.items() if t=='ATTR' and v.get('key')=='Value' and v.get('x')==664)
        a['valueVisible']=False
        with self.assertRaisesRegex(ValueError,'C6 容值'):
            self.run_bank()

    def test_duplicate(self):
        a=next(v for (t,k),v in self.r.items() if t=='ATTR' and v.get('key')=='Name' and v.get('value')=='={Value}')
        a.update(valueVisible=True,x=939,y=575)
        with self.assertRaisesRegex(ValueError,'容值重复'):
            self.run_bank()

    def test_issue_change(self):
        self.new['drc']=[]
        with self.assertRaisesRegex(ValueError,'原生检查'):
            check_exports(self.old,self.new)

    def test_wrong_project(self):
        self.new['net']['projectId']='other'
        with self.assertRaisesRegex(ValueError,'不同工程'):
            check_exports(self.old,self.new)

    def test_missing_ref(self):
        with self.assertRaisesRegex(ValueError,'位号不唯一或缺失'):
            inspect(self.uid,self.r,self.new,['C6','C999'])


if __name__=='__main__':
    unittest.main(verbosity=2)
