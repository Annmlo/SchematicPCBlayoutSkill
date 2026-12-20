"""Local archive checks only. No EDA write calls."""
from audit_drill import *
import argparse,subprocess
CASES=[
('图板配对','004 同号不代表同版。查 S01 所属板组与 USB1 的 Unique ID。','study pair 4 S01 B01 USB1','板组不同','study pair 4 S01 B02 USB1','Unique ID 一致','只证明身份。脚号、分单元和网络另核。'),
('构图节距','006 的 C27 一排从 20 压缩到 10 个原单位，试排会怎样？','compose draft 6 S01 C27 --origin 30 -60 --pitch 10','节距','compose draft 6 S01 C27 --origin 30 -60 --pitch 20','练习草案','保持节距。目标页另查字框、母线各端及模块占位。'),
('机械与禁区','006 B01 左下 30 mil 方块能直接用吗？先查孔槽和区域类型。','space probe 6 B01 1 65 65 95 95','9015','space area 6 B01 9026','COPPER','孔槽 9015 和区域 9022、9026 需要分开。9026 是第 2 层禁铜，不能据此签收摆放。撤销该位置可用的判断。'),
('器件脚号','20005 C19 的第二个目标脚能任意换成 U1.36 吗？','place compare 20005 B01 C19 --to U1.24 U1.36','网名不符','place compare 20005 B01 C19 --to U1.24 U1.23','GEOMETRY_ONLY','先锁定两端网名和脚号。二维距离只用于比较候选。'),
('换层顺序','20005 NRST 路径缺少哪个换层证据？','route verify 20005 B01 NRST --ends SW1.2 R14.1 --rows 4670 5482 4668 4666','4666','route verify 20005 B01 NRST --ends SW1.2 R14.1 --rows 4670 5482 4668 4426 4666','96.30033','补回原行 4426。只核指定行中心线，不含孔壁长度，未验证完整回流。'),
('接口间隔','20005 顶面同一排标注是否等距？','visual check 20005 B01 6046 6048 6052 6056 6073 --axis y --equal','不等距','visual check 20005 B01 6046 6048 6052 6056 6073 --axis y','698.5129','撤销等距假设。共轴仍成立。保留分组空档并查实际字体外缘。')]
def run_cases():
    log=[]
    for title,prompt,bad,bmsg,good,gmsg,limit in CASES:
        trials=[]
        for cmd,rc,marker in [(bad,2,bmsg),(good,0,gmsg)]:
            name,*args=cmd.split()
            r=subprocess.run([sys.executable,'-B','-X','utf8',str(Path(__file__).with_name(name+'.py')),*args],capture_output=True,encoding='utf8',timeout=90)
            msg=r.stdout+r.stderr
            require(r.returncode==rc and marker in msg and 'Traceback'not in msg,(title,r.returncode,msg[-300:]))
            trials.append(dict(cmd=cmd,rc=rc,marker=marker,output=msg))
        log.append(dict(title=title,prompt=prompt,limit=limit,trials=trials))
    write(L7/'六组实操.json',log)
    return [i['title']for i in log]
def fetch7(n,c=None):
    x=load(n);r=read(result7(n));e=read(exercises(n))
    require(all(v[k]==x[k] for v in [r,e] for k in ['uid','no','sourceSHA']),'工程版本冲突')
    orig={p['code']:p for p in x['docs']if p['type']in DESIGN}
    require(len(orig)==len(r['docs'])and set(orig)=={p['code']for p in r['docs']},'文档覆盖')
    for d in r['docs']:
        require(all(d.get(k)==orig[d['code']].get(k) for k in ('board','sha256','uuid')),'文档版本冲突')
    require(orig,'无图板文档')
    if not c:return r,e
    c=c.upper();require(c in orig,'页板不存在')
    d=next(d for d in r['docs']if d['code']==c)
    j=next((j for j in e['docs']if j['code']==c),None)
    if j:require(j['uuid']==d['uuid'],'练习版本冲突')
    return d,j
def main():
    p=argparse.ArgumentParser();p.add_argument('task',choices=['show','row','drill','cases','recheck'])
    p.add_argument('n',type=int,nargs='?');p.add_argument('code',nargs='?');p.add_argument('key',nargs='?')
    args=p.parse_args()
    if args.task=='cases':print(run_cases());return
    require(args.n is not None,'缺编号')
    if args.task in ('row','drill'):require(args.code,'缺文档号')
    d,e=fetch7(args.n,args.code)
    if args.task=='row':
        require(args.key and args.key.isdigit(),'缺原行号')
        k=int(args.key);x=load(args.n);q=next(v for v in x['docs']if v['code']==d['code'])
        require(q['first']<=k<=q['last'],'原行不在该文档')
        with zipfile.ZipFile(rawpath(x))as z:
            active_rows=active(selected(z,q))
            row=next((v for v in active_rows.values() if v[0]==k),None)
            require(row,'非当前有效行')
            out=dict(uuid=d['uuid'],sourceSHA=x['sourceSHA'],row=row)
    elif args.task=='drill':
        require(e,'无可练对象')
        out=dict(**sub(d,'code uuid board'),tests=[t for t in e['tests'] if not args.key or t['check']==args.key],retest=e['retest'])
        require(out['tests'],'无此练习')
    elif args.task=='recheck':
        require(not args.code,'复查按完整工程执行，只填编号')
        x=load(args.n);layers=[join7(x,fn)for fn in (base,graph,scene,report,raw,plan,data,file5,f6,mfile)]
        lib={};jobs=list(stream7(x,lib));fresh=[examine7(q,rr,layers,lib)for q,rr in jobs]
        require(fresh==d['docs'],'与留档不符，逐项对照后再重建')
        out=dict(sourceSHA=x['sourceSHA'],status='ARCHIVE_COMPARISON_ONLY',stats=d['stats'],design='UNKNOWN')
        print(json.dumps(out,ensure_ascii=False))
        if any(t['state']in ('FAIL','UNKNOWN') for r in fresh for t in r['checks']):raise SystemExit(2)
        return
    elif args.code:out=d
    else:out=dict(**sub(d,'name no sourceSHA stats'),docs=[sub(z,'code uuid board notes')for z in d['docs']])
    print(json.dumps(out,ensure_ascii=False,indent=1))
if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,OSError,TypeError,StopIteration,zipfile.BadZipFile,subprocess.TimeoutExpired)as exc:print('STOP',str(exc)or '资料不足',file=sys.stderr);sys.exit(2)
