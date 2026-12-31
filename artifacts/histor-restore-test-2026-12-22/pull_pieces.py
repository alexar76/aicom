import subprocess, sys, time, threading, pathlib
W="/var/tmp/histor-restore-stream-20261222"; D=pathlib.Path(sys.argv[1]); N=10
SSH=["ssh","-o","BatchMode=yes","-o","ServerAliveInterval=15","-o","ServerAliveCountMax=4","-o","ConnectTimeout=20","histor-new"]
taken=set(); lock=threading.Lock(); state={"files":[], "done":set()}; got=0; t0=time.time(); stop=False
def lister():
    global stop
    while not stop:
        r=subprocess.run(SSH+[f"ls -1 {W}"],capture_output=True,text=True)
        if r.returncode==0:
            n=r.stdout.split(); state["done"]={x for x in n if x.endswith("-DONE")}
            with lock: state["files"]=[x for x in sorted(n) if x[:2] in("v.","m.") and not x.endswith(".part")]
            if "m-DONE" in state["done"] and not state["files"]: stop=True
        time.sleep(3)
def worker():
    global got
    while not stop:
        with lock:
            f=next((x for x in state["files"] if x not in taken),None)
            if f: taken.add(f)
        if not f: time.sleep(1); continue
        p=D/(f+".tmp")
        with open(p,"wb") as h: r=subprocess.run(SSH+[f"stat -c %s {W}/{f} >&2; cat {W}/{f}"],stdout=h,stderr=subprocess.PIPE,text=True)
        size=next((int(x) for x in r.stderr.split() if x.isdigit()),-1)
        if r.returncode==0 and p.stat().st_size==size:
            p.rename(D/f); subprocess.run(SSH+[f"rm -f {W}/{f}"])
            with lock: got+=size; print(f"{time.strftime('%H:%M:%S',time.gmtime())} {f} {got/1e9:.2f} GB {got/1e6/(time.time()-t0):.1f} MB/s",flush=True)
        else:
            print("retry",f,r.returncode,size,flush=True); time.sleep(3)
        with lock:
            if (D/f).exists(): state["files"]=[x for x in state["files"] if x!=f]
            else: taken.discard(f)
ts=[threading.Thread(target=lister)]+[threading.Thread(target=worker) for _ in range(N)]
[t.start() for t in ts]; [t.join() for t in ts]; print("ALL DONE",got)
