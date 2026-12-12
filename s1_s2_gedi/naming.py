import os, re
from pathlib import Path
from .config import Config
from .regions import Site

def _base_path() -> str:
    return Config.get_work_dir()

def site_file(country: str, name: str) -> Path:

    base_path = _base_path()
    path = os.path.join(base_path, 'sites', country, f'{name}.json')
    return Path(path)


def window(year: int) -> tuple[str, str]:
    return f'{year}-{Config.get_window_start()}', f'{year + 1}-{Config.get_window_start()}'


def _mask_tag(mask_type: str) -> str:
    code = Config.get_mask_codes()[mask_type]
    return f'_{code}' if code else ''


def dataset_product(list_sats: list[str], mask_type: str) -> str:
    """Tag for the chosen satellites and mask, e.g. 'S1_S2_GEDI' (Sentinel-1 + 2, mangrove) or 'CH_L8_Wetland_GEDI'.
    Codes are sorted, so the same choice always gives the same name whatever order it was picked in."""
    codes = sorted(Config.get_band_codes()[s] for s in list_sats)
    return '_'.join(codes) + _mask_tag(mask_type) + '_GEDI'


def dataset_name(site: Site, year: int, list_sats: list[str], mask_type: str) -> str:
    return f'{site.country}_{site.name}_{year}_{year + 1}_{dataset_product(list_sats, mask_type)}'


def shot_name(site: Site, year: int, mask_type: str) -> str:
    # shot numbers depend on the mask, not on the satellites
    return f'{site.country}_{site.name}_{year}_{year + 1}{_mask_tag(mask_type)}_GEDI_shot_number'


def shot_report_name(mask_type: str) -> str:
    return f'shot_number_check_report{_mask_tag(mask_type)}.csv'


def dataset_folder(site: Site, list_sats: list[str], mask_type: str) -> str:
    return f'Biomass_{site.country}_{site.name}_{dataset_product(list_sats, mask_type)}'


def shot_dir(site: Site) -> Path:

    base_path = _base_path()
    path = os.path.join(base_path, 'data', site.country, site.name, 'shot_number')
    return Path(path)

def dataset_dir(site: Site, list_sats: list[str], mask_type: str) -> Path:

    base_path = _base_path()
    path = os.path.join(base_path, 'data', site.country, site.name, dataset_product(list_sats, mask_type))
    return Path(path)

def repo_dir(site: Site) -> str:
    parent = site.parent
    return f'{parent}/{site.name}' if parent else site.name

def tiling_file(site: Site, mask_type: str) -> Path:
    # one file per mask: which pieces are kept depends on the mask's land cover (Mangrove keeps the original name)
    base_path = _base_path()
    path = os.path.join(base_path, 'tiling', site.country, f'{site.name}{_mask_tag(mask_type)}.json')
    return Path(path)

def job_file(site: Site) -> Path:
    base_path = _base_path()
    path = os.path.join(base_path, 'jobs', f'{site.country}_{site.name}.json')
    return Path(path)

