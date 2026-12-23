"""python -I spike/p2/estate_run.py OLD.exe NEW.exe

stzlib's own .haro tests on v0.92 (shared) and v0.93, whole output compared, numbers masked. SKIPPED by name: security/, and every
test naming the OS boundary or the node supervisor (they write real access rules). Three at a time; a differing one is rerun alone on both."""
import os,re,subprocess,sys,json
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); import paths
OLD,NEW=[os.path.abspath(x) for x in sys.argv[1:3]]
main,sha=paths.stzlib_main(); base=os.path.join(main,'libraries','stzlib','base','test')
allt=sorted(os.path.join(d,n) for d,_,ns in os.walk(base) for n in ns if n.endswith('.haro'))
bad=re.compile(rb'icacls|setacl|os_?boundary|node_?supervisor|boundary',re.I)
skip=[t for t in allt if os.sep+'security'+os.sep in t or bad.search(open(t,'rb').read()) or re.search('boundary|supervisor',t)]
tests=[t for t in allt if t not in skip]
env=dict(os.environ,STZ_ENGINE_DIR='C:/haro-engine',HARO_NOIMAGE='1',HARO_HOME=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for k in('HARO_PATH','HARO_PARSER'): env.pop(k,None)
M=re.compile(r'\d+(?:[.,]\d+)*|0x[0-9a-fA-F]+|[A-Za-z]:[\\/]\S*(?:Temp|tmp)\S*')
def run(exe,t,lim=20):
    try:
        r=subprocess.run([exe,os.path.basename(t)],cwd=os.path.dirname(t),env=env,capture_output=True,timeout=lim,stdin=subprocess.DEVNULL)
        return [r.returncode,(r.stdout+r.stderr).decode('utf-8','replace').replace('\r\n','\n')]
    except subprocess.TimeoutExpired: return [None,'OVER']
def lib(exe):
    r=subprocess.run([exe,'prefix',os.path.join(main,'libraries','stzlib','base','stzBase.ring')],capture_output=True,env=env,timeout=900)
    if r.returncode: sys.exit('no kept library: '+r.stderr.decode('utf-8','replace')[-400:])
print('stzlib',sha,len(tests),'tests; SKIPPED',len(skip),':',', '.join(os.path.relpath(s,base) for s in skip),flush=True)
def go(exe,ts,n=3):
    lib(exe)
    with ThreadPoolExecutor(n) as ex: return dict(zip(ts,ex.map(lambda t:run(exe,t),ts)))
eq=lambda a,b:a[0]==b[0] and M.sub('N',a[1])==M.sub('N',b[1])
A=go(OLD,tests); print('old done',sum(a[0]==0 for a in A.values()),flush=True)
B=go(NEW,tests); print('new done',sum(b[0]==0 for b in B.values()),flush=True)
over=[t for t in tests if A[t][0] is None or B[t][0] is None]; d=[t for t in tests if t not in over and not eq(A[t],B[t])]
B2=go(NEW,d,1); A2=go(OLD,d,1)
print('same',len(tests)-len(over)-len(d),'over 20 s',len(over),'rerun',len(d),'one-build-only over',[os.path.relpath(t,base) for t in over if (A[t][0] is None)!=(B[t][0] is None)])
for t in d:
    n=os.path.relpath(t,base)
    if eq(A2[t],B2[t]): print('  same alone:',n); continue
    x,y=A2[t][1].split('\n'),B2[t][1].split('\n'); k=next((i for i in range(min(len(x),len(y))) if M.sub('N',x[i])!=M.sub('N',y[i])),min(len(x),len(y)))
    print('  %s: %s exit %s/%s\n    old %r\n    new %r'%('unstable' if not eq(A[t],A2[t]) else 'DIFFER',n,A2[t][0],B2[t][0],(x+[''])[min(k,len(x))][:170],(y+[''])[min(k,len(y))][:170]))
