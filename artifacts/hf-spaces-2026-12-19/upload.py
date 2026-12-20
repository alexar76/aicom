"""Create the five static Spaces under alexar76 and upload them. One attempt; receipts.json stops a second run.
The token (HF_TOKEN, else ~/.cache/huggingface/token) needs "create repos and manage repos created by this token"; never printed.
uv run --no-project --with huggingface_hub python -I upload.py"""
import json, os, sys, time
from pathlib import Path
from huggingface_hub import HfApi

here = Path(__file__).resolve().parent
receipts = here / 'receipts.json'
if receipts.exists():
    sys.exit('already uploaded: ' + receipts.read_text())
api = HfApi(token=os.environ.get('HF_TOKEN'))  # else ~/.cache/huggingface/token
owner = api.whoami()['name']
assert owner == 'alexar76', 'wrong account: ' + owner
done = {}
for d in sorted((here / 'spaces').iterdir()):
    repo = f'{owner}/{d.name}'
    api.create_repo(repo, repo_type='space', space_sdk='static', exist_ok=False)
    info = api.upload_folder(repo_id=repo, repo_type='space', folder_path=str(d),
                             commit_message='Copy of the free tool at modelmarket.dev/services')
    files = sorted(api.list_repo_files(repo, repo_type='space'))
    done[repo] = {'url': f'https://huggingface.co/spaces/{repo}', 'commit': info.oid, 'files': len(files),
                  'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    receipts.write_text(json.dumps(done, indent=1))
    print(repo, done[repo]['url'])
