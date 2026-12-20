"""嘉立创官方 CLI 只读回读。必须显式指定现有会话、工程和活动原理图页。"""
import argparse, datetime, os, subprocess, sys, json
from sheet_plan import ROOT,local,require,dump
EDA=os.environ.get('LCEDA_CLI') or 'lceda-pro'

def cli(*args,code=''):
    p=subprocess.run([EDA,*args],input=code.encode('utf8'),capture_output=True,timeout=180)
    require(p.returncode==0,'CLI 失败 '+p.stderr.decode('utf8','replace')[:300])
    o=json.loads(p.stdout.decode('utf-8-sig'))
    require(o.get('ok') is True and o.get('value') is not None,'CLI 无有效结果 '+str(o.get('error',''))[:260])
    return o['value']

def snapshot(session,project,page,check,pins=False):
    require(cli('mode','query').get('mode')=='ONLINE','必须为 ONLINE')
    require(any(s['sessionId']==session and s['status']=='alive' for s in cli('session','list')),'会话已失效')
    args=json.dumps([project,page,check,pins])
    code="""const [project,page,runCheck,withPins]="""+args+""";
const get=async()=>{
 const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 if(!d||d.documentType!==1||d.uuid!==page||d.parentProjectUuid!==project)throw Error("wrong active project/page");
 return d;
};
const doc=await get(),fm=eda.sys_FileManager, nc=eda.sch_Netlist;
const source=await fm.getDocumentSource();
const net=JSON.parse(await nc.getNetlist());
const c=await eda.sch_PrimitiveComponent.getAll();
const w=await eda.sch_PrimitiveWire.getAll();
const texts=await eda.sch_PrimitiveText.getAll();
const rect=await eda.sch_PrimitiveRectangle.getAll();
const pinLocations={};
if(withPins){
 for (const comp of c) {
  if(comp.getState_ComponentType()!=='part')continue;
  const ref=comp.getState_Designator(),id=comp.getState_PrimitiveId();
  if(!ref || Object.hasOwn(pinLocations,ref))throw Error('duplicate designator or multi-unit part');
  const pp=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id);
  if(!pp?.length)throw Error('no pin records '+ref);
  pinLocations[ref]={id,pins:pp.map(o=>[String(o.pinNumber),o.x,o.y,o.primitiveId])}
 }
}
const drc=runCheck ? await eda.sch_Drc.check(true,false,true) : null;
const status=await eda.sch_SourceDocument.getPersistState({projectId:project});
const again=await get();
const second=await fm.getDocumentSource();
const body=s=>s.split("\\n").slice(1).join("\\n");
if(again.tabId!==doc.tabId || body(source)!==body(second))throw Error("active tab or content changed during read");
return {doc,source,net,c,w,texts,rect,drc,status,pinLocations};
"""
    result=cli('invoke','--session',session,'--timeout','155000','--code-file','-',code=code)
    require(result['net']['projectId']==project and result['source'].strip(),'网表未绑定此项目或缺原文')
    require(all(isinstance(result[k],list)for k in ['rect','texts','w','c']),'图元回读异常')
    require(result['status']['ok'] is True and (not check or isinstance(result['drc'],list)),'原生检查或保存状态未知')
    result['capture']={'mode':'ONLINE','timeUTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),
                       'session':session,'requestedDrc':check}
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('session','project','page','out'):ap.add_argument(name)
    ap.add_argument('--drc',action='store_true',help='显式运行原生原理图检查')
    ap.add_argument('--pins',action='store_true',help='逐件取本页唯一位号的真实引脚，遇到多单元或空脚表停止')
    a=ap.parse_args()
    dest=local(a.out)
    require(dest.suffix.lower()=='.json' and not dest.exists(),'请使用工作区内全新的 JSON 文件')
    tmp=local(ROOT/'02_抽取数据/JLC_图板复现库/.工作缓存')
    tmp.mkdir(parents=True,exist_ok=True)
    os.environ.update(TEMP=str(tmp),TMP=str(tmp),TMPDIR=str(tmp))
    data=snapshot(a.session,a.project,a.page,a.drc,a.pins)
    dest.parent.mkdir(exist_ok=True,parents=True)
    with dest.open('x',encoding='utf8')as f:f.write(dump(data))
    print('READ_ONLY',dest,'图页器件及符号',len(data['c']),'导线组',len(data['w']),'图框矩形',len(data['rect']),'DRC',len(data['drc']) if a.drc else 'UNKNOWN')
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError) as e:sys.exit('回读失败 '+str(e))
