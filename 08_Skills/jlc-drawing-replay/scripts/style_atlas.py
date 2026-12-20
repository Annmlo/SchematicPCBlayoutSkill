"""从本例原生矢量图与样板量测生成离线教学页，无 EDA 写入。"""
from hashlib import sha256
from xml.etree import ElementTree as ET
import json
from sheet_plan import EX,FC,local,read,require,validate

def safe_data(s):
    return json.dumps(s,ensure_ascii=False).replace('<',r'\u003c')

def make():
    plan=read(EX/'F103_A3/分区.json')
    require(validate(plan)==9,'本练习只支持已核实的九个模块')
    small=read(EX/'F103_A4/分区.json')
    require(validate(small)==9,'A4 模块数')
    raw=read(FC/'核验资料/在线重开回读.json')
    table=read(EX/'样板实测.json')['samples'][1]
    blob=(FC/'最终原理图.svg').read_bytes()
    require(sha256(blob).hexdigest()=='8795d3c33fc44e1c056279cc703c92cd8108393731d3ccdc25d972d80e72a244','需使用本例固定源图')
    source=blob.decode('utf8')
    node=ET.fromstring(source)
    # 只接受本次经核对的原生器件、连线、文字和符号图元，不执行样板脚本。
    body,=[o for o in node if o.get('class')=='shapeBox']
    require(len(body)==477 and bool(raw['doc']['uuid']),'图源已更换，先人工复核')
    ET.register_namespace('','http://www.w3.org/2000/svg')
    ids={o['primitiveId'] for o in raw['texts']}
    for o in list(body):
        if o.get('c_partid')=='sheet' or o.get('id') in ids or (o.tag.endswith('}g') and not o.get('c_partid')):
            body.remove(o)
    require(len(body)==458,'原图元集合改变')
    require(not any(o.tag.endswith('}image') for o in body.iter()),'器件示意图需另核')
    for o in body.iter():
        require(o.tag.split('}')[-1] in ('g','text','tspan','polyline','path','circle','rect','ellipse','image','defs','pattern','mask'),'异常内容')
        for k,v in o.attrib.items():
            require(not k.lower().startswith('on') and ('href' not in k.lower() or v.startswith(('data:image/png','data:image/jpeg','#'))),'异常引用')
    raw_svg=ET.tostring(body,encoding='unicode')
    slots={}
    for id0,o in zip(('in','reg','reset','boot','swd','io','xtal','mcu','dec'),raw['rect'],strict=True):
        x,y=o['topLeftX'],o['topLeftY']
        slots[id0]=[x,y,x+o['width'],y-o['height']]
    template=local('08_Skills/jlc-drawing-replay/assets/构图课.html').read_text('utf8')
    for k,v in [('@@PLAN@@',safe_data([plan,small])),('@@SLOTS@@',safe_data(slots)),('@@REF@@',safe_data(table['modules'])),('@@ART@@',raw_svg)]:
        require(template.count(k)==1,k)
        template=template.replace(k,v)
    local(EX/'从初排到统一风格.html').write_text(template,'utf8')
    print('离线教学页包含',len(body),'个原生视觉对象。打开后由浏览器核对占位。')
if __name__=='__main__':make()
