""" Shot numbers."""
from .regioninfo import RegionInfo
from .naming import shot_dir, shot_name, shot_report_name, dataset_dir, dataset_name
import rasterio, time, numpy as np, pandas as pd, ee
from .config import Config
from .datasets import raster_pixels, table_shots
from .locals import match_shots, read_band15_tiles, compare, paint, write_ids


def shot_number_files(info: RegionInfo, mask_ok: ee.Image, y: int, list_sats: list[str],
                      mask_type: str) -> tuple[str,  dict[str, object] | None]:

    site = info.site
    name = site.name
    gx = info.gx
    folder = dataset_dir(site, list_sats, mask_type)
    t0 = time.time()
    sname = shot_name(site, y, mask_type)
    if (shot_dir(site)/ f'{sname}.tif').exists():
        return 'exists', None
    dname = dataset_name(site, y, list_sats, mask_type)
    single = folder / f'{dname}.tif'
    ref = [single] if single.exists() else sorted(folder.glob(f'{dname}-*.tif'))
    if not ref:
        return 'no_file', None
    with rasterio.open(ref[0]) as src:
        if src.count != len(Config.get_expected_bands(list_sats)):
            return 'bad_bands', None
    if len(ref) > 1:
        print(f'{len(ref)} tiles; joined for the check')
    pix = raster_pixels(info, mask_ok, y)
    shots = table_shots(info, y)
    print(f'{len(pix):,} GEDI pixels ({int(pix.isna().any(axis=1).sum())} incomplete) | {len(shots):,} table shots')
    matched = match_shots(pix, shots, gx)
    unmatched = int(matched['shot_number'].isna().sum())
    by_cell = int((matched['how'] == 'cell').sum())
    old_agbd, profile, transform = read_band15_tiles(ref)
    inside = np.ones(old_agbd.shape, bool)
    best = None
    for tie in ('low', 'high'):
        new_agbd, sid = paint(matched.dropna(subset=['shot_number']), gx, transform, old_agbd.shape, inside, tie)
        cmp = compare(new_agbd, old_agbd)
        bad = cmp['only_in_old'] + cmp['value_diffs']
        if best is None or bad < best[0]:
            best = (bad, tie, cmp, sid)
    bad, tie, cmp, sid = best
    sid = np.where((old_agbd != Config.get_nodata()) & np.isfinite(old_agbd), sid, Config.get_id_nodata())
    ok = bad == 0
    print(f'{len(pix):,} GEDI pixels ({unmatched} unmatched) | {cmp} -> {"MATCH" if ok else "MISMATCH"}')
    if ok:
        shot_dir(site).mkdir(parents = True, exist_ok = True)
        write_ids(shot_dir(site) / f'{sname}.tif', sid, profile, transform)
        matched[['shot_number', 'beam', 'delta_time', 'agbd', 'col', 'row', 'how']].to_csv(
            shot_dir(site) / f'{sname}_shots.csv', index=False)
    row = {'region': name, 'window': f'{y}-{y + 1}', 'gedi_pixels': len(pix), 'unmatched': unmatched,
        'matched_by_cell': by_cell, **cmp, 'edge_rule': tie, 'match': ok,
        'unique_shots': int(np.unique(sid[sid != Config.get_id_nodata()]).size), 'written': ok,
        'minutes': round((time.time() - t0) / 60, 1)}
    # add this year to the piece's report file right away (keeps rows from earlier runs)
    path = shot_dir(site) / shot_report_name(mask_type)
    old = pd.read_csv(path) if path.exists() else pd.DataFrame()
    if len(old):
        old = old[old['window'] != row['window']]
    pd.concat([old, pd.DataFrame([row])]).sort_values('window').to_csv(path, index=False)
    return 'done', row # Runtime will append row to a separate report 