""" Module for pushing to Hugging Face. """
import glob
from .auth import hf_owns_repo
from .naming import repo_dir, dataset_name, dataset_product, dataset_dir, shot_dir, shot_name, shot_report_name
from huggingface_hub import HfApi
from .config import Config
from .regions import Site
from pathlib import Path

def push_to_hf(site: Site, api: HfApi, repo_id: str, list_sats: list[str], mask_type: str, years: list | None = Config.get_years()) -> None:

    is_owner = hf_owns_repo(api, repo_id)
    in_repo = set(api.list_repo_files(repo_id, repo_type='dataset'))
    to_upload = []
    product = dataset_product(list_sats, mask_type) # also the repo subfolder, e.g. S1_S2_GEDI
    local_dir = dataset_dir(site, list_sats, mask_type)

    for y in years:
        dest = f'{repo_dir(site)}/{product}/{dataset_name(site, y, list_sats, mask_type)}.tif'
        if dest in in_repo:
            continue
        if (any(local_dir.glob(f'{dataset_name(site, y, list_sats, mask_type)}*.tif'))
              and (shot_dir(site) / f'{shot_name(site, y, mask_type)}.tif').exists()):  # exported AND passed step B
            to_upload.append(y)
    if to_upload:
        api.upload_folder(folder_path=local_dir, path_in_repo=f'{repo_dir(site)}/{product}',
                          repo_id=repo_id, repo_type='dataset',
                          allow_patterns=[f'{dataset_name(site, y, list_sats, mask_type)}*.tif' for y in to_upload],
                          commit_message=f'{site.name}: {product} files', create_pr = (not is_owner))
        print(f'{site.name}: uploaded {product} for {to_upload}')
    # shot_number files, CSVs and the check report (small)
    if shot_dir(site).exists():
        api.upload_folder(folder_path=shot_dir(site), path_in_repo=f'{repo_dir(site)}/shot_number', repo_id=repo_id,
                        repo_type='dataset', allow_patterns=[f'{shot_name(site, y, mask_type)}*' for y in Config.get_years()] + [shot_report_name(mask_type)],
                        commit_message=f'{site.name}: GEDI shot_number (int64)', create_pr = (not is_owner))
        print(f'{site.name}: shot_number uploaded')
