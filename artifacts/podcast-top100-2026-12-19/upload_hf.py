"""Create the dataset alexar76/top-100-us-podcasts-rss-archives-2026 on Hugging Face from hf/ and upload it.
One attempt; hf-receipt.json stops a second run. The token comes from HF_TOKEN or ~/.cache/huggingface/token
(huggingface_hub's own lookup) and is never printed.
  python3 build_kaggle.py && uv run --no-project --with huggingface_hub python -I upload_hf.py"""
import json, os, sys, time
from pathlib import Path
from huggingface_hub import HfApi

here = Path(__file__).resolve().parent
receipt = here / 'hf-receipt.json'
if receipt.exists():
    sys.exit('already uploaded: ' + receipt.read_text())
api = HfApi(token=os.environ.get('HF_TOKEN'))
owner = api.whoami()['name']
assert owner == 'alexar76', 'wrong account: ' + owner
repo = f'{owner}/top-100-us-podcasts-rss-archives-2026'
api.create_repo(repo, repo_type='dataset', exist_ok=False)
info = api.upload_folder(repo_id=repo, repo_type='dataset', folder_path=str(here / 'hf'),
                         commit_message='Top 100 US podcasts: RSS archives and transcription cost, measured 2026-12-19')
files = sorted(api.list_repo_files(repo, repo_type='dataset'))
out = {'repo': repo, 'url': f'https://huggingface.co/datasets/{repo}', 'commit': info.oid, 'files': files,
       'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
receipt.write_text(json.dumps(out, indent=1) + '\n')
print(json.dumps(out))
