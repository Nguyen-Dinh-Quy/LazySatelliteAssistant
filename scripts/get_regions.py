"""Download regions from the Hugging Face repo onto the HPC server.

Inside tmux, with a read token set:
    read -s -p "Paste HF token: " HF_TOKEN; echo; export HF_TOKEN
    python3 get_regions.py --repo username/repo-name CaMau CanGio

The repo can also come from the HF_REPO_ID environment variable (export HF_REPO_ID=username/repo-name),
so --repo can be left out. Files land in OUT/{REGION}/<dataset folder>/ (e.g. S1_S2_GEDI) and
OUT/{REGION}/shot_number/. Downloaded files are skipped, so it can be re-run after a dropped connection.
"""
import argparse
import os
import time

from huggingface_hub import hf_hub_download, list_repo_files

OUT = '/project/carbon-stock/vietnam_mangrove'

parser = argparse.ArgumentParser(description = 'Download regions from a Hugging Face dataset repo.')
parser.add_argument('regions', nargs = '+', help = 'region names, as the top-level folders in the repo')
parser.add_argument('--repo', default = os.environ.get('HF_REPO_ID'),
                    help = 'dataset repo, username/repo-name (default: $HF_REPO_ID)')
args = parser.parse_args()
if not args.repo:
    parser.error('give the dataset repo with --repo or set HF_REPO_ID')
REPO, regions = args.repo, args.regions
files = [f for f in list_repo_files(REPO, repo_type='dataset') if f.split('/')[0] in regions]
print(len(files), 'files')
for i, f in enumerate(files, 1):
    for attempt in range(1, 6):
        try:
            print(f'[{i}/{len(files)}] {f}', flush=True)
            hf_hub_download(REPO, f, repo_type='dataset', local_dir=OUT)
            break
        except Exception as e:
            print('  retry in 30 s:', str(e)[:100], flush=True)
            time.sleep(30)
print('All done')
