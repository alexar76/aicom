"""mk.py KIT host container prod_dir=main_dir ... : full compare; writes KIT/tree with the files that differ or are new."""
import sys,subprocess,hashlib,os,re,shutil
kit,host,c,*pairs=sys.argv[1:]
out=os.path.join(os.environ['W'],'kits',kit); shutil.rmtree(out,ignore_errors=True); os.makedirs(out+'/tree')
exp={};before={}
for pair in pairs:
    pd,md=pair.split('=')
    r=subprocess.run(['ssh','-o','ConnectTimeout=15',host,f"docker exec {c} sh -c 'find {pd} -type f ! -name \"*.pyc\" ! -name \"._*\" | tr \"\\n\" \"\\0\" | xargs -0 -r sha256sum'"],capture_output=True,text=True).stdout
    prod={m[2]:m[1] for m in (re.match(r'^([0-9a-f]{64})  (.*)$',l) for l in r.splitlines()) if m}
    files=subprocess.run(['git','ls-files','--',md],capture_output=True,text=True).stdout.splitlines()
    main={pd+f[len(md):]:f for f in files}
    ch=new=0; only=[p for p in prod if p not in main and '/tests/' not in p]
    for p,f in sorted(main.items()):
        if '/tests/' in f: continue
        h=hashlib.sha256(open(f,'rb').read()).hexdigest()
        if prod.get(p)==h: exp[p]=h; before[p]=h; continue
        if p in prod: ch+=1; before[p]=prod[p]; tag='M'
        else: new+=1; tag='A'
        print('  ',tag,p)
        exp[p]=h; d=out+'/tree'+p; os.makedirs(os.path.dirname(d),exist_ok=True); shutil.copy(f,d)
    print(f'{kit}: {pd}: prod {len(prod)} files, changed {ch}, new {new}, only in prod {len(only)}: {only[:6]}')
for n,d in (('expect.txt',exp),('before.txt',before)):
    open(f'{out}/{n}','w').write(''.join(f'{h}  {p}\n' for p,h in sorted(d.items())))
