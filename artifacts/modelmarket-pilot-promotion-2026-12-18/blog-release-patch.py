from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parent
live_link=Path('/var/www/modelmarket-blog')
release_root=Path('/var/www/modelmarket-blog-releases')
starts=('20261218-114000','20261219-114000')
first='20261218-075000'
campaign_slugs={
 starts[0]:'get-a-transcription-quote-for-a-podcast-episode',
 starts[1]:'will-one-gigabyte-last-a-week-in-japan',
}
def live():
    path=Path(os.readlink(live_link))
    check_release(path)
    return path

def check_release(path):
    if path.parent!=release_root or not (path/'blog').is_dir():
        raise RuntimeError(f'Unexpected blog release {path}')

def chain_path(stamp):
    text=(Path('/root')/f'blog-schedule-{stamp}'/'switch.sh').read_text()
    path=Path(next(line.removeprefix('PREP=') for line in text.splitlines() if line.startswith('PREP=')))
    check_release(path)
    return path

def digest(file):
    return sha256(file.read_bytes()).hexdigest() if file.is_file() else None

def atomic_copy(src,target):
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent,prefix='.pilot-release-',delete=False) as t:
        temp=Path(t.name)
        with src.open('rb') as f:
            shutil.copyfileobj(f,t)
        os.fchmod(t.fileno(),stat.S_IMODE(target.stat().st_mode) if target.exists() else 0o644)
    os.replace(temp,target)

def patch_files(key):
    folder=root/'patches'/key
    data=json.loads((folder/'manifest.json').read_text())
    for name in data:
        file=Path(name)
        if file.is_absolute() or any(component in ('..','.') for component in file.parts):
            raise RuntimeError('Invalid relative file name')
        if digest(folder/'files'/file)!=data[name][1]:
            raise RuntimeError(f'Unexpected source digest {key}: {name}')
    return data

def compare(target,key,data):
    diffs=[]
    for f,(expected,updated) in data.items():
        dest=target/'blog'/f
        actual=digest(dest)
        if dest.is_symlink() or actual not in (expected,updated):
            diffs.append((key,f,actual,expected))
    return diffs

def update(target,key,data):
    if compare(target,key,data):
        raise RuntimeError(f'Blog release changed before update: {key}')
    files=root/'patches'/key/'files'
    for f,(expected,updated) in sorted(data.items(), key=lambda row: row[0] in ('index.html','feed.xml','sitemap.xml')):
        dest=target/'blog'/f
        if digest(dest)==updated:
            continue
        if dest.exists():
            backup=root/'original'/target.name/f
            if not backup.exists():
                backup.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(dest,backup)
        atomic_copy(files/f,dest)
        if digest(dest)!=updated:
            raise RuntimeError(f'Bad post-copy hash {f}')

mode=sys.argv[1]
stage='20261217-200000'
first_path=chain_path(first)
if mode in ('preflight','install'):
    targets=[(stage,live())]
    for folder in sorted((root/'patches').iterdir()):
        key=folder.name
        if key not in (stage,*starts):
            targets.append((key,chain_path(key)))
    prepared=[(key,target,patch_files(key)) for key,target in targets]
    for key in starts:
        patch_files(key)
    conflicts=[conflict for key,target,data in prepared for conflict in compare(target,key,data)]
    if conflicts:
        for conflict in conflicts[:60]: print('DIFF',*conflict)
        sys.exit(f'{len(conflicts)} conflicts; no changes made')
    print(f'{len(prepared)} existing releases validated')
    if mode=='install':
        for key,target,data in prepared:
            update(target,key,data)
            print('staged',key,len(data),flush=True)
elif mode=='publish':
    key=sys.argv[2];slug=campaign_slugs[key]
    when=datetime.strptime(key,'%Y%m%d-%H%M%S').replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc)<when:
        sys.exit('Scheduled start has not arrived')
    target=live()
    if (target/'blog'/slug/'index.html').is_file():
        print('already published',slug)
        sys.exit(0)
    data=patch_files(key)
    if target==first_path and not compare(target,key,data):
        update(target,key,data)
        print('published article, index, feed and sitemap',slug)
    else:
        subset={f:v for f,v in data.items() if f.startswith(slug+'/')}
        assert slug+'/index.html' in subset
        update(target,key,subset)
        print('published article into newer live release',slug)
    for path in (f'/blog/{slug}/',f'/blog/{slug}/cover.webp','/blog/'):
        subprocess.run(['curl','-fsS','--max-time','15','-o','/dev/null','https://modelmarket.dev'+path],check=True)
    keyfiles=list((live()/'blog').glob('*.txt'))
    index_key=next((f.stem for f in keyfiles if len(f.stem)==32),None)
    if index_key:
        payload=json.dumps({'host':'modelmarket.dev','key':index_key,
           'keyLocation':'https://modelmarket.dev/blog/'+index_key+'.txt',
           'urlList':[f'https://modelmarket.dev/blog/{slug}/','https://modelmarket.dev/blog/','https://modelmarket.dev/blog/feed.xml']})
        subprocess.run(['curl','-fsS','--max-time','15','-o','/dev/null','-w','IndexNow %{http_code}\n',
           '-H','Content-Type: application/json','--data',payload,'https://api.indexnow.org/indexnow'])
else:
    raise RuntimeError('Unknown mode')
