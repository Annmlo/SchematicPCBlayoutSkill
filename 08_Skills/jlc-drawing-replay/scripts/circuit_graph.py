"""Construct board-specific evidence graphs. Never union two nets from separate sheets or boards."""
from circuit_scan import *
import itertools
def text(v):return val(v).strip()
def role(c):
    """Type suggestions, preserving their basis. A designator alone cannot identify an IC."""
    tags=' '.join(str(t) for t in c.get('tags') or [])
    name=text(c.get('model'))
    ref=c.get('ref','').upper()
    tests=[
      ('机械/标识','二维码|安装孔|铜柱|螺丝孔|散热片|固定孔|Mechanical_Mount'),
      ('磁珠','磁珠|Ferrite Bead'),('保护','TVS|ESD|静电和浪涌|自恢复保险|熔断器|保险丝'),
      ('晶振','晶振|Crystal|Resonator|谐振器|振荡器'),
      ('开关按键','轻触开关|按键开关|拨码开关|按键/开关|Tactile Switch'),
      ('发光器件','发光二极管|Light Emitting Diode|^LED$'),('电阻','贴片电阻|Chip Resistor|^电阻|^Resistors|插件电阻'),
      ('电容','^电容|^Capacitors|MLCC|铝电解电容|钽电容|陶瓷电容'),('电感','功率电感|贴片电感|^电感 |Power Inductor'),
      ('连接器','连接器|排针|排母|Connectors|Headers|接线端子'),
      ('控制器','单片机|微控制器|Microcontroller|中央处理器|微处理器|MCU/MPU'),
      ('稳压','线性稳压|LDO|Low Dropout|Linear Voltage Regulator|稳压芯片'),
      ('开关电源','DC.DC|降压转换|升压转换|开关稳压|Buck Converter|Boost Converter|开关电源芯片'),
      ('电源管理','电源管理|电源芯片|充电管理|电池管理|PMIC|电池充电|电压基准'),
      ('模拟','运算放大|比较器|运放|Operational Amplifier|Comparator|仪表放大|精密放大'),
      ('数据转换','模数转换|数模转换|ADC芯片|数模芯片|Analog to Digital|Digital to Analog'),
      ('驱动','电机驱动|栅极驱动|半桥驱动|驱动芯片|栅极驱动器|Gate Driver'),
      ('通信','收发器|USB转换|接口芯片|数字隔离|光耦合|通信模块|以太网芯片|Transceiver|接口扩展'),
      ('传感','传感器|温湿度|陀螺仪|加速度计|Sensors'),('存储','存储器|EEPROM|Flash|SDRAM|存储芯片'),
      ('晶体管','MOSFET|场效应管|三极管|晶体管|BJT'),('二极管','二极管|Schottky|Rectifier')]
    for kind,pat in tests:
        if re.search(pat,tags,re.I):return kind,'器件分类'
    if re.match('^STM32[A-Z0-9]|^STC[0-9]|^GD32[A-Z]|^ESP32',name,re.I):return '控制器','型号候选'
    if re.search('螺丝孔|铜柱孔|散热片|二维码|固定孔|MountingHole',name,re.I):return '机械/标识','名称候选'
    k=re.sub(r'[0-9].*','',ref)
    return {'C':'电容','R':'电阻','L':'电感','FB':'磁珠','D':'二极管','SW':'开关按键','KEY':'开关按键','LED':'发光器件',
            'J':'连接器','CN':'连接器','USB':'连接器','FPC':'连接器','Q':'晶体管','LDO':'稳压','TP':'测试点','Y':'晶振'}.get(k,'未定'),'位号候选' if k not in ('U','IC') else '未知'
def pinclass(s):
    k=text(s).upper().replace(' ','')
    for pat,f in [
      (r'(?:[ADP]?GND|GNDI|GNDA|GNDD|VSS|AVSS|DVSS|EP_GND|PGND|VSSA)(?:[_-]?\d+)?','地脚'),
      (r'(?:VOUT|V_OUT|OUT_V|VO|LDO_OUT|REGOUT|VREG_OUT)\d*','电源输出候选'),
      (r'(?:VIN|V_IN|VDDI|AVCC|VCC|VCCA|VCCB|VDD|VDDA|AVDD|DVDD|VDDIO|VBAT|PVIN|PVDD|VDDCORE|VCCIO|VCCIN|VCCINT|VDDUSB)(?:[_-]?\d+)?','供电脚候选'),
      (r'(?:[0-9]+OE#|DISABLE|EN|ENABLE|CE|SHDN|STBY|SLEEP|PWR_ON|ON/OFF|DISABLE|OE|NEN|ENB|!EN|~EN)(?:_N|#|\d+)?','使能'),
      (r'(?:NRST|NRESET|RESET|RST|RESETB|MR|POR|RSTB|!RESET|~RESET|RST_N|RESET_N|RESET#|RST#)','复位'),
      (r'(?:BOOT[01]|BOOT_SEL|BOOTMODE|BOOT_CFG\d*)','启动选择'),
      (r'(?:FB|VSEN|VSENSE|FEEDBACK|FBK|VFB|ADJ|VADJ|SENSE)[+-]?\d*','反馈/检测'),
      (r'(?:SW|LX|PHASE|SWITCH|PH)\d*','开关节点候选'),
      (r'(?:XTAL[12]?|XI|XO|OSC(?:32)?_?(?:IN|OUT)|XIN|XOUT|CLKIN|CLKOUT|HSE_IN|HSE_OUT|LSE_IN|LSE_OUT)','时钟'),
      (r'(?:(?:U?S?ART\d*_)?TXD?\d*|DOUT|OUT(?:\d+)?[AB]?|[AB]OUT\d*|[12AB]OUT|TXD_OUT)','输出候选'),
      (r'(?:(?:U?S?ART\d*_)?RXD?\d*|DIN|IN(?:\d+)?[AB]?[+-]?|[AB]IN[+-]?|[12AB]IN[+-]?|INP|INN|VIN\+|VIN-)','输入候选'),
      (r'(?:SCL|SDA|SCK|MOSI|MISO|SPI_.+|I2C_.+|SWDIO|SWCLK|D\+|D-|USB_D[PМM])','总线端'),
      (r'NC|DNC|N/C|N\.C\.','保留')]:
        if re.fullmatch(pat,k):return f
    return ''
def netclass(s):
    k=s.upper().strip()
    if not k:return '无网'
    if re.fullmatch(r'(?:[DAPSRF]?GND|GND[ADPSF]|VSS|VSSA|AGND|PGND|DGND|SGND|GNDS|GNDP|GND_SYS|GND_ISO)(?:[_-]?\d+)?',k):return '参考地候选'
    if re.fullmatch(r'[+-]?(?:\d+(?:\.\d+)?V(?:\d+)?|[AD]?VCC|VDD|VCCA|VCCB|VDDIO|VDDA|AVDD|DVDD|VBAT|VIN|VBUS|VOUT|VSYS|VUSB|VCCIO|VCCINT|VDDCORE|BAT\+|VDDQ)(?:[_-]?[A-Z0-9]+)?',k):return '电源候选'
    if re.search(r'(^|[_/])(N?RST|N?RESET|BOOT\d*|SWDIO|SWCLK|JTAG|TCK|TMS|TDI|TDO)([_/#\d]|$)',k):return '启动/复位/调试'
    if re.search(r'(^|[_/])(XTAL|OSC|OSC32|MCLK|CRYSTAL|HSE|LSE|CLKIN|CLKOUT)',k):return '时钟候选'
    if re.search(r'(^|[_/])(SDA|SCL|IIC|I2C|I2S|SCK|MOSI|MISO|SPI|USB|TXD?|RXD?|USART|UART|CAN|RS485|DP|DM|D[+-])([_/+-]|\d|$)',k):return '接口候选'
    if re.search(r'(^|[_/])(FB|ADC|DAC|AIN|SENSE|VREF|REF|ISENSE|VSENSE)([_/+-]|\d|$)',k):return '采样/反馈候选'
    if re.search(r'(^|[_/])(EN|PG|ENABLE|PWM|DIR|GATE|CS|IRQ|INT|SHDN|STBY)([_/+-]|\d|$)',k):return '控制候选'
    return '匿名' if k.startswith('$') else '其他'
def endpoint(pin,c):
    number,name,ty,k,normal,mirror=pin
    # Native SCH_PAGE mirror is a reflection of page X after rotation.
    hit=mirror if c['mirror'] and (c['rotation'] or 0)%180==90 else normal
    if not hit:return [],[],[]
    return hit[2],hit[3],hit[4]
def zones(q):
    result=[];used=set()
    def inside(x,y,r):return num(x) and num(y) and r[1]<=x<=r[3] and r[2]<=y<=r[4]
    for r in sorted(q['rects'],key=lambda r:(r[3]-r[1])*(r[4]-r[2])):
        parts=[p for p in q['parts'] if inside(p['x'],p['y'],r) and p['id'] not in used]
        if not parts:continue
        notes=[a for a in q['notes'] if inside(a[1],a[2],r) and a[3].strip()]
        notes.sort(key=lambda t:(min(abs(t[2]-r[2]),abs(t[2]-r[4])),len(t[3])))
        result.append(dict(frame=r[0],captions=[[a[0],a[3][:100]] for a in notes[:4]],members=[p['id'] for p in parts]))
        used.update(p['id'] for p in parts)
    return result
def pageview(q):
    zs=zones(q);counts=Counter();members=[];groups=defaultdict(list)
    for c in q['parts']:
        kind,why=role(c);counts[kind]+=1
        members.append([c['ref'],c['id'],kind,why,c['model'],c['line']])
        for p in c['pins']:
            ids,names,flags=endpoint(p,c)
            for w in ids:groups[w].append([c['ref'],p[0],p[1],c['id'],p[3]])
    return dict(code=q['code'],uuid=q['uuid'],board=q['board'],title=q['title'],schematic=q['schematic'],zones=zs,
                counts=counts,members=members,groups=groups,named={i:a['names'] for i,a in q['wires'].items() if a['names']})
def pad_signatures(d):
    """Signature includes pad number, coordinates and geometry. Never equate two whole footprints."""
    wanted={q['uuid']:q for q in d['docs'] if q['type']=='FOOTPRINT'}
    result={}
    if not wanted:return result
    with zipfile.ZipFile(rawpath(d)) as z,z.open(entry(z)) as f:
        for uid,q in wanted.items():
            f.seek(q['offset'])
            raw=f.read(q['size'])
            if sha(raw)!=q['sha256']:raise ValueError('封装原文已变化')
            pads={}
            for line in io.BytesIO(raw):
                if b'"PAD"' not in line[:100]:continue
                h,b=split(line)
                if h['type']!='PAD':continue
                if not b:pads.pop(h['id'],None);continue
                a=json.loads(b)
                if not isinstance(a,dict):continue
                pads[h['id']]=[val(a.get('num')),a.get('centerX'),a.get('centerY'),a.get('padAngle'),a.get('layerId'),a.get('hole'),a.get('defaultPad'),a.get('specialPad')]
            if pads and all(v[0] and num(v[1]) and num(v[2]) for v in pads.values()):
                sig=sorted(json.dumps(v,sort_keys=True,ensure_ascii=False) for v in pads.values())
                result[uid]=[sha('\n'.join(sig).encode()),len(pads),q.get('title')]
    return result
def newboard(b,pages,foot):
    ss=defaultdict(list);multi=Counter();refcount=Counter(c['ref'] for c in b['placed'].values() if c['ref'])
    for q in pages:
        for c in q['parts']:
            if c['uid'] and c['ref']:ss[c['ref'],c['uid']].append((q,c))
    devices={};map_pin={};pins=[];groups=defaultdict(list);nets=defaultdict(list)
    for i,c in b['placed'].items():
        links=ss.get((c['ref'],c['uid']),[]) if refcount[c['ref']]==1 else []
        diff=[sc for q,sc in links if sc['foot'] and c['foot'] and sc['foot']!=c['foot']]
        if diff:
            matches=all((c['foot'] or '').startswith(b['uuid']+'_') and c['device'] and sc['device']==c['device']
                        and sc['foot'] in foot and c['foot'] in foot and foot[c['foot']][:2]==foot[sc['foot']][:2] for sc in diff)
            if matches:state='LOCAL_PADS'
            else:links=[];state='FOOTPRINT?'
        elif not links:state='BOARD'
        else:state='IDENTITY'
        a=links[0][1] if links else c
        kind,basis=role(a)
        devices[i]=dict(ref=c['ref'],uid=c['uid'],model=a['model'],value=a['value'],kind=kind,basis=basis,line=c['line'],state=state,
                        compare=[[sc['foot'],c['foot'],foot.get(sc['foot']),foot.get(c['foot'])] for sc in diff],
                        sources=[[q['code'],sc['id'],sc['part'],sc['line']] for q,sc in links],pads=[])
        for q,sc in links:
            for p in sc['pins']:
                map_pin.setdefault((i,p[0]),[]).append((q,sc,p))
    for i,n,net,k,tail in b['pads']:
        j=len(pins)
        a=dict(id=i,pad=n,net=net,line=k,ref=devices.get(i,{}).get('ref',''),name='',role='',state='BOARD' if net else 'EMPTY')
        if i in devices:devices[i]['pads'].append(j)
        choices=map_pin.get((i,n),[])
        if len(choices)==1 and n:
            q,sc,p=choices[0];ids,names,flags=endpoint(p,sc)
            a.update(page=q['code'],obj=sc['id'],lib=p[3],name=p[1],role=pinclass(p[1]),wires=ids,labels=names,unit=sc['unit'])
            if net:
                if len(names)>1:a['state']='AMBIGUOUS'
                elif names:a['state']='BOTH' if names==[net] else 'CONFLICT'
                elif len(ids)==1:
                    a['state']='UNTITLED';groups[q['code'],ids[0]].append(j)
                else:a['state']='ID_ONLY'
            elif names:a['state']='BLANK_PAD'
        elif len(choices)>1:a['state']='MULTI'
        if net:nets[net].append(j)
        pins.append(a)
    for indexes in groups.values():
        variants={pins[j]['net'] for j in indexes}
        if len(variants)>1:
            for j in indexes:pins[j]['state']='AMBIGUOUS'
        elif len({(pins[j]['id'],pins[j]['pad']) for j in indexes})>=2:
            for j in indexes:pins[j]['state']='GROUP'
    # Local direction hints are never accepted as proof of device behavior.
    kinds={name:netclass(name) for name in nets}
    return dict(code=b['code'],uuid=b['uuid'],board=b['board'],boardTitle=b['boardTitle'],title=b['title'],devices=devices,pins=pins,
                nets=nets,kinds=kinds,states=Counter(p['state'] for p in pins),pages=[q['code'] for q in pages])
def enrich(b):
    dev=b['devices'];pins=b['pins'];nets=b['nets'];kinds=b['kinds'];links=[];modules=[];paths=[]
    good={'BOTH','GROUP'}
    def cls(j):return dev.get(pins[j]['id'],{}).get('kind','未定')
    def name(j):return pins[j]['net']
    def grade(js):
        states={pins[j]['state'] for j in js}
        if states & {'CONFLICT','AMBIGUOUS','MULTI','BLANK_PAD'}:return '待消歧'
        if states<=good:return '图板有据'
        return '板侧候选'
    def add(rule,js):
        if js:links.append(dict(rule=rule,pads=list(js),grade=grade(js)))
    def active(j):return pins[j]['state'] not in ('CONFLICT','AMBIGUOUS','MULTI','BLANK_PAD') and name(j)
    rail={n for n,k in kinds.items() if k=='电源候选'}
    gnd={n for n,k in kinds.items() if k=='参考地候选'}
    down=defaultdict(list);up=defaultdict(list);cap=defaultdict(list);ind=defaultdict(list)
    passive={'电容','电阻','电感','磁珠','保护','二极管','晶振','发光器件','开关按键','测试点','机械/标识'}
    for i,c in dev.items():
        js=[j for j in c['pads'] if name(j)];kind=c['kind']
        if not js:continue
        if len(js)==2 and len(c['pads'])==2 and name(js[0])!=name(js[1]):
            a,t=js;names={name(a),name(t)}
            if kind=='电阻':
                if len(names & rail)==1 and not names & gnd:
                    add('接电源电阻',js);up[next(iter(names-rail))].append(js)
                elif len(names & gnd)==1 and not names & rail:
                    add('接地电阻',js);down[next(iter(names-gnd))].append(js)
                elif not names & gnd:add('跨网电阻',js)
            if kind=='电容' and len(names & gnd)==1:
                z=next(iter(names-gnd));cap[z].append(js)
                add('电源对地电容' if z in rail else '节点对地电容',js)
            if kind in ('电感','磁珠'):
                add('串接磁性元件',js)
                for j in js:ind[name(j)].append(js)
        if kind in passive:continue
        def valid(j):return active(j) and pins[j].get('unit')=='EXACT'
        input_pins=[];output_pins=[];controls=[];returns=[];sw=[]
        for j in js:
            if not valid(j):continue
            p=pins[j];f=p['role'];k=p['name'].strip().upper()
            if name(j) in gnd and f=='地脚':returns.append(j)
            elif f=='供电脚候选' and name(j) in rail:input_pins.append(j)
            if f in ('使能','启动选择','复位','反馈/检测','时钟'):controls.append(j)
            if kind in ('稳压','开关电源','电源管理'):
                if k in ('IN','INPUT','VIN','PVIN','V_IN') and name(j) not in gnd and j not in input_pins:input_pins.append(j)
                if k in ('OUT','OUTPUT','VOUT','V_OUT','VO','LDO_OUT') and name(j) not in gnd:output_pins.append(j)
                if f=='开关节点候选':sw.append(j)
        signal=[j for j in js if name(j) not in gnd|rail]
        neighbors=set()
        for j in signal:
            if len(nets[name(j)])<=24:
                neighbors.update(pins[u]['id'] for u in nets[name(j)] if pins[u]['id']!=i and pins[u]['id'] in dev)
        if signal or input_pins or returns:
            modules.append(dict(id=i,kind=kind,feeds=input_pins,returns=returns,controls=controls,signal=signal,neighbors=sorted(neighbors)))
        if kind=='连接器':continue
        for j in controls:add(pins[j]['role']+'依赖',[j])
        if input_pins and returns:add('同器件供电与地脚',input_pins+returns)
        if not input_pins:continue
        for o in output_pins:
            if name(o) not in {name(j) for j in input_pins}:add('电源器件输入输出候选',input_pins+[o]+returns)
        for s in sw:add('开关脚候选',[s])
    def compress(js):
        return list(dict.fromkeys(js))
    for n,js in nets.items():
        if n in gnd | rail:continue
        if n in up and n in down:
            for a,t in itertools.islice(itertools.product(up[n],down[n]),12):add('双电阻中点',a+t)
        sense=[j for j in js if active(j) and pins[j]['role'] in ('使能','启动选择','复位','反馈/检测','输入候选')]
        if sense:
            for pair in up[n]+down[n]:add('控制或输入偏置',pair+sense)
            if (up[n] or down[n]) and cap[n]:
                for pair in cap[n]:add('RC支路',compress((up[n] or down[n])[0]+pair+sense))
        for j in js:
            if not active(j):continue
            if cls(j)=='发光器件' and (up[n] or down[n]):
                add('指示支路',compress((up[n] or down[n])[0]+dev[pins[j]['id']]['pads']))
            if cls(j)=='晶振' and cap[n]:add('晶振并接电容',[j]+cap[n][0])
            if pins[j]['role']=='开关节点候选' and cls(j) in ('稳压','开关电源','电源管理'):
                for pair in ind[n]:
                    other=next(u for u in pair if name(u)!=n)
                    add('开关脚与电感',[j]+pair+(cap[name(other)][0] if cap[name(other)] else []))
        if len({pins[j]['id'] for j in js})<2:continue
        tx=[j for j in js if active(j) and pins[j]['role']=='输出候选' and cls(j) not in passive|{'连接器','稳压','开关电源','电源管理'}]
        rx=[j for j in js if active(j) and pins[j]['role'] in ('输入候选','使能','复位') and cls(j) not in passive|{'连接器'}]
        if kinds[n]=='接口候选' or any(pins[j]['role']=='总线端' for j in js):
            add('接口同网端点',js)
        if len(tx)==1 and rx and all(pins[t]['id']!=pins[tx[0]]['id'] for t in rx):
            add('输出到输入候选',tx+rx)
        elif len(tx)>1:add('多个输出标记',tx)
        elif tx:add('输出与其他端点',tx+[j for j in js if j not in tx])
    # Close a named source-load-return topology only on matched, explicit endpoint evidence.
    byrail=defaultdict(list)
    for m in modules:
        if m['kind']=='连接器':continue
        for j in m['feeds']:
            if pins[j]['state'] in good:byrail[name(j)].append(m)
    for m in modules:
        if m['kind'] not in ('稳压','开关电源','电源管理'):continue
        src=m['id'];feed=[j for j in m['feeds'] if pins[j]['state'] in good and pins[j]['name'].upper() in ('IN','INPUT','VIN','V_IN','PVIN')]
        if not feed:continue
        potentials=[]
        for j in dev[src]['pads']:
            if pins[j]['state'] not in good:continue
            if pins[j]['name'].upper() in ('OUT','OUTPUT','VOUT','V_OUT','VO','LDO_OUT'):potentials.append(([j],name(j)))
            if pins[j]['role']=='开关节点候选':
                for pair in ind[name(j)]:
                    if cls(pair[0])=='电感' and all(pins[u]['state'] in good for u in pair):
                        end=next(u for u in pair if name(u)!=name(j))
                        potentials.append(([j]+[u for u in pair if u!=end]+[end],name(end)))
        for out,vout in potentials:
            if vout not in rail or vout in {name(t) for t in feed}:continue
            if any(name(t) in gnd for t in feed):continue
            seen=set()
            for load in byrail[vout]:
                dst=load['id']
                if dst==src or dst in seen or load['kind'] in ('未定','机械/标识'):continue
                seen.add(dst)
                dstfeed=[j for j in load['feeds'] if name(j)==vout and pins[j]['state'] in good]
                ref=next(((a,t) for a in load['returns'] for t in m['returns'] if name(a)==name(t) and all(pins[u]['state'] in good for u in (a,t))),None)
                if not ref:continue
                paths.append(dict(input=feed,output=out,load=dstfeed,back=list(ref),source=src,target=dst,rail=vout,ground=name(ref[0])))
    # Find passives that actually span two nodes of an active part, including trimmers with tied pads.
    bridges=defaultdict(list)
    for i,c in dev.items():
        if c['kind'] not in ('电容','电阻','磁珠','电感'):continue
        js=c['pads']
        if js and all(active(j) for j in js):
            pair=frozenset(name(j) for j in js)
            if len(pair)==2:bridges[pair].append(js)
    for m in modules:
        owner=dev[m['id']]
        if owner['kind'] not in ('模拟','电源管理','稳压','开关电源'):continue
        rows=[j for j in owner['pads'] if active(j)]
        for j in rows:
            p=pins[j]
            if p['role']=='反馈/检测':
                if up[name(j)] and down[name(j)]:
                    for a,t in itertools.islice(itertools.product(up[name(j)],down[name(j)]),8):
                        add('反馈脚与双电阻',a+[j]+t)
            if owner['kind']=='模拟' and p['role']=='输出候选':
                for t in rows:
                    if pins[t]['role']!='输入候选' or name(j)==name(t):continue
                    for pair in bridges[frozenset([name(j),name(t)])]:
                        add('输出到输入的无源支路',[j]+pair+[t])
    b.update(modules=modules,links=links,paths=paths)
def reason(n):
    src=read(base(n));pages=[q for q in src['docs'] if 'parts' in q];boards=[]
    archive=load(n)
    if src['sourceSHA']!=archive['sourceSHA']:raise ValueError('底稿与源包不同版')
    foot=pad_signatures(archive)
    for b in src['docs']:
        if 'pads' not in b:continue
        matched=[q for q in pages if b['board'] and q['board']==b['board']]
        v=newboard(b,matched,foot);enrich(v);boards.append(v)
    result={k:src[k] for k in ('no','uid','group','name','sourceSHA')}
    result.update(pages=[pageview(q) for q in pages],boards=boards)
    stats=Counter()
    for q in result['pages']:
        stats.update(zones=len(q['zones']),wireTouch=len(q['groups']))
    for b in boards:
        stats.update(b['states']);stats.update(netCount=len(b['nets']),modules=len(b['modules']),dependencies=len(b['links']),powerPaths=len(b['paths']))
        stats.update('r_'+a['rule'] for a in b['links'])
    result['stats']=stats
    write(graph(n),result)
    return dict(no=n,state='GRAPH',sourceSHA=src['sourceSHA'],stats=stats)
def run(n):
    try:return reason(n)
    except Exception:
        traceback.print_exc();return dict(no=n,state='ERROR')
if __name__=='__main__':batch(run,'图板关联.json')
