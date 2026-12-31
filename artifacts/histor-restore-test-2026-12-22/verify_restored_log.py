# Restored main log: recompute each leaf from its label, compare with the stored node, rebuild the tree bottom-up and compare every stored
# node on the way. A node whose children were lost on 8 December is taken as stored; the signed root must come out.
import sys,os,json,hashlib,subprocess,time,base64
from concurrent.futures import ProcessPoolExecutor
H=hashlib.sha256; S=65536; SIZE=int(sys.argv[1]); ROOT=sys.argv[2]
def q(sql): return subprocess.Popen(["docker","exec",os.environ.get("CONTAINER","histor-restore-test"),"psql","-U","histor","-d",os.environ.get("DB","histor"),"-qAtc",sql],stdout=subprocess.PIPE)
def nodes(a,b,lo,hi):
    d={}
    for l in q(f"select level,idx,hash from log_nodes where level between {lo} and {hi} and idx>=({a}::bigint>>level) and idx<(({b}::bigint+(1::bigint<<level)-1)>>level)").stdout:
        v,i,h=l.decode().strip().split("|"); d[int(v),int(i)]=bytes.fromhex(h)
    return d
def up(known,stored,lo,hi,a,b,st):
    for v in range(lo+1,hi+1):
        for i in range(a>>v,b>>v):
            l,r=known.get((v-1,2*i)),known.get((v-1,2*i+1)); s=stored.get((v,i))
            if l and r:
                c=H(b"\1"+l+r).digest(); known[v,i]=c
                if s is None: st["node_absent"]+=1
                elif s!=c: st["node_bad"]+=1
                else: st["node_ok"]+=1
            elif s: known[v,i]=s; st["node_taken"]+=1
def chunk(a):
    b=min(a+S,SIZE); stored=nodes(a,b,0,16); st=dict.fromkeys(("labels","leaf_ok","leaf_bad","leaf_absent","node_ok","node_bad","node_absent","node_taken"),0); known={}
    for l in q(f"copy (select leaf_index, encode(convert_to(body,'UTF8'),'base64') from labels where leaf_index>={a} and leaf_index<{b}) to stdout").stdout:
        i,body=l.rstrip(b"\n").split(b"\t"); i=int(i); doc=json.loads(base64.b64decode(body.replace(b"\\n",b"")))
        h=H(b"\0"+json.dumps(doc,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).digest(); st["labels"]+=1; s=stored.get((0,i))
        if s is None: st["leaf_absent"]+=1
        elif s!=h: st["leaf_bad"]+=1
        else: st["leaf_ok"]+=1
        known[0,i]=h if s in(None,h) else s
    for k,v in stored.items():
        if k[0]==0: known.setdefault(k,v)
    up(known,stored,0,16,a,b,st)
    keep={k:v for k,v in known.items() if k[0]==16 or b-a<S}
    return a,st,keep
def main():
    t=time.time(); T={}; known={}
    with ProcessPoolExecutor(8) as ex:
        for n,(a,st,k) in enumerate(ex.map(chunk,range(0,SIZE,S)),1):
            known.update(k)
            for x,y in st.items(): T[x]=T.get(x,0)+y
            if n%8==0: print(f"{time.time()-t:.0f}s {n} of {-(-SIZE//S)} {T}",flush=True)
    st=dict.fromkeys(T,0); up(known,nodes(0,SIZE,17,40),16,24,0,SIZE,st)
    for x,y in st.items(): T[x]+=y
    def sub(a,b):
        n=b-a
        if n&(n-1)==0 and a%n==0: return known[n.bit_length()-1,a//n]
        k=1<<((n-1).bit_length()-1); return H(b"\1"+sub(a,a+k)+sub(a+k,b)).digest()
    print("TOTAL",T); print("signed root reproduced:",sub(0,SIZE).hex()==ROOT,f"{time.time()-t:.0f}s")
if __name__=="__main__": main()
