""" Local functions: match shot number to GEDI, read bands, compare matches, etc, create shot_number files """
import rasterio, os, math
import numpy as np, pandas as pd
from .config import Config
from rasterio import Affine
from pathlib import Path


def cell_of(x: pd.Series, y: pd.Series, gx: list[float]) -> tuple[np.ndarray, np.ndarray]:
    # 25 m GEDI cell (col, row) containing point x, y; works for cell corners and centres alike
    return (np.floor((np.asarray(x, float) - gx[2]) / gx[0] + 1e-6).astype(np.int64),
            np.floor((np.asarray(y, float) - gx[5]) / gx[4] + 1e-6).astype(np.int64))


def match_shots(pix: pd.DataFrame, shots: pd.DataFrame, gx: list[float], tol: float = 1e-3) -> pd.DataFrame:
    # Attach shot_number to each raster pixel.
    # 1st: same beam + nearest delta_time (within tol s). 2nd, for pixels still without a clean match:
    # same 25 m cell + beam, closest agbd. A match counts only if the table agbd equals the raster agbd.
    pix = pix.copy().reset_index(drop=True)
    for c in ['px', 'py', 'agbd', 'beam', 'delta_time']:              # numbers, even if the list is empty
        pix[c] = pd.to_numeric(pix[c], errors='coerce').astype(float)
    pix = pix.dropna(subset=['px', 'py', 'agbd', 'beam', 'delta_time']).reset_index(drop=True)
    pix['beam'] = pix['beam'].round().astype(int)
    # pixelCoordinates() gives GEDI pixel units (column/row, +0.5 at the centre), not metres
    pix['col'] = np.floor(pix['px'].to_numpy(float)).astype(np.int64)
    pix['row'] = np.floor(pix['py'].to_numpy(float)).astype(np.int64)
    sh = shots.copy()
    for c in ['beam', 'delta_time', 'agbd_table', 'sx', 'sy']:
        sh[c] = pd.to_numeric(sh[c], errors='coerce').astype(float)
    sh = sh.dropna(subset=['beam', 'delta_time', 'agbd_table', 'sx', 'sy'])
    sh['beam'] = sh['beam'].astype(int)
    sh['col'], sh['row'] = cell_of(sh['sx'], sh['sy'], gx)

    first = pd.merge_asof(pix.sort_values('delta_time'),
                          sh[['shot_number', 'beam', 'delta_time', 'agbd_table']].sort_values('delta_time'),
                          on='delta_time', by='beam', direction='nearest', tolerance=tol)
    first['how'] = 'time'
    first['agbd_diff'] = (first['agbd'] - first['agbd_table']).abs()
    good = first['agbd_diff'] <= 0.01
    rest = first.loc[~good, pix.columns]
    if len(rest):
        cand = rest.merge(sh[['shot_number', 'beam', 'col', 'row', 'agbd_table']], on=['col', 'row', 'beam'], how='left')
        cand['agbd_diff'] = (cand['agbd'] - cand['agbd_table']).abs()
        cand = cand.sort_values('agbd_diff').drop_duplicates(subset=['col', 'row'], keep='first')
        cand['how'] = 'cell'
        first = pd.concat([first[good], cand], ignore_index=True)
    first.loc[first['agbd_diff'] > 0.01, 'shot_number'] = np.nan     # no clean match
    return first


def grid_index(xc: np.ndarray, yc: np.ndarray, gx: list[float], tie: str) -> tuple[np.ndarray, np.ndarray]:
    # 25 m cell (col, row) under 10 m pixel centres (1-D arrays); tie decides centres exactly on a cell edge.
    fx = (xc - gx[2]) / gx[0]
    fy = (yc - gx[5]) / gx[4]
    if tie == 'low':      # an edge point belongs to the cell on its right / below
        return np.floor(fx + 1e-9).astype(np.int64), np.floor(fy + 1e-9).astype(np.int64)
    return np.ceil(fx - 1e-9).astype(np.int64) - 1, np.ceil(fy - 1e-9).astype(np.int64) - 1


def paint(matched: pd.DataFrame, gx: list[float], transform: Affine, shape: tuple[int, int], inside: np.ndarray, tie: str) -> tuple[np.ndarray, np.ndarray]:
    # agbd (float32) and shot_number (int64) on the 10 m grid: each 10 m pixel takes the GEDI cell under its centre.
    H, W = shape
    agbd = np.full(shape, Config.get_nodata(), np.float32)
    sid = np.full(shape, Config.get_id_nodata(), np.int64)
    if len(matched) == 0:
        return agbd, sid
    mcol, mrow = matched['col'].to_numpy(np.int64), matched['row'].to_numpy(np.int64)
    ids = matched['shot_number'].astype('int64').to_numpy()       # exact: parsed from the 18-digit text
    vals = matched['agbd'].to_numpy(np.float32)
    c0, r0 = mcol.min(), mrow.min()
    lut = np.full((mrow.max() - r0 + 1, mcol.max() - c0 + 1), -1, np.int64)   # GEDI cell -> row in `matched`
    lut[mrow - r0, mcol - c0] = np.arange(len(matched))

    # the part of the 10 m grid that can touch those cells
    x10, y10 = transform.c, transform.f
    x_lo, x_hi = gx[2] + gx[0] * (c0 - 1), gx[2] + gx[0] * (mcol.max() + 2)
    y_hi, y_lo = gx[5] + gx[4] * (r0 - 1), gx[5] + gx[4] * (mrow.max() + 2)
    j0, j1 = max(int((x_lo - x10) // 10), 0), min(int((x_hi - x10) // 10) + 1, W)
    i0, i1 = max(int((y10 - y_hi) // 10), 0), min(int((y10 - y_lo) // 10) + 1, H)
    xc = x10 + 10 * (np.arange(j0, j1) + 0.5)
    yc = y10 - 10 * (np.arange(i0, i1) + 0.5)
    gc, gr = grid_index(xc, yc, gx, tie)                          # 1-D: columns and rows separately
    gc, gr = gc - c0, gr - r0
    okc = (gc >= 0) & (gc < lut.shape[1])
    okr = (gr >= 0) & (gr < lut.shape[0])
    sub = np.full((i1 - i0, j1 - j0), -1, np.int64)
    sub[np.ix_(okr, okc)] = lut[np.ix_(gr[okr], gc[okc])]
    hit = (sub >= 0) & inside[i0:i1, j0:j1]
    agbd[i0:i1, j0:j1][hit] = vals[sub[hit]]
    sid[i0:i1, j0:j1][hit] = ids[sub[hit]]
    return agbd, sid


def compare(new_agbd: np.ndarray, old_agbd: np.ndarray) -> dict[str, int]:
    NODATA = Config.get_nodata()
    old_v = (old_agbd != NODATA) & np.isfinite(old_agbd)     # NaN outside the study area = no data
    new_v = new_agbd != NODATA
    both = old_v & new_v
    return {'old_pixels': int(old_v.sum()), 'new_pixels': int(new_v.sum()),
            'only_in_old': int((old_v & ~new_v).sum()), 'only_in_new': int((new_v & ~old_v).sum()),
            'value_diffs': int((both & (new_agbd != old_agbd)).sum())}


def read_old_band15(path: str | Path) -> tuple[np.ndarray, dict, Affine]:
    with rasterio.open(path) as src:
        names = list(src.descriptions)
        band = names.index('GEDI_AGBD') + 1 if 'GEDI_AGBD' in names else src.count # GEDI is always the last band
        out = np.empty((src.height, src.width), np.float32)
        for _, win in src.block_windows(band):
            out[win.row_off:win.row_off + win.height, win.col_off:win.col_off + win.width] = src.read(band, window=win)
        return out, src.profile, src.transform


def write_ids(path: str | Path, sid: np.ndarray, profile: dict, transform: Affine) -> None:
    prof = {'driver': 'GTiff', 'height': sid.shape[0], 'width': sid.shape[1], 'count': 1,
            'dtype': 'int64', 'crs': profile['crs'], 'transform': transform, 'nodata': Config.get_id_nodata(),
            'compress': 'deflate', 'predictor': 2, 'tiled': True, 'blockxsize': 512, 'blockysize': 512,
            'BIGTIFF': 'IF_SAFER'}
    with rasterio.open(path, 'w', **prof) as dst:
        dst.write(sid, 1)
        dst.set_band_description(1, 'shot_number')
        dst.update_tags(1, description='GEDI L4A shot_number (OOOOOBBRRGNNNNNNNN), 0 = no shot')
    with rasterio.open(path) as chk:                       # read back: the IDs must survive exactly
        back = chk.read(1)
    assert back.dtype == np.int64 and np.array_equal(back, sid), 'shot_number changed on write'


def read_band15_tiles(paths: list[str | Path]) -> tuple[np.ndarray, dict, Affine]:
    # Band 15 of an S1-S2-GEDI export, joining the tiles Earth Engine writes for large areas.
    if len(paths) == 1:
        return read_old_band15(paths[0])
    metas = []
    for p in paths:
        with rasterio.open(p) as src:
            metas.append((src.transform, src.height, src.width))
    t0 = metas[0][0]
    left = min(t.c for t, h, w in metas)
    top = max(t.f for t, h, w in metas)
    right = max(t.c + t.a * w for t, h, w in metas)
    bottom = min(t.f + t.e * h for t, h, w in metas)
    H, W = round((top - bottom) / -t0.e), round((right - left) / t0.a)
    out = np.full((H, W), Config.get_nodata(), np.float32)
    for p, (t, h, w) in zip(paths, metas):
        part, profile, _ = read_old_band15(p)
        r0, c0 = round((top - t.f) / -t0.e), round((t.c - left) / t0.a)
        out[r0:r0 + h, c0:c0 + w] = part
    return out, profile, rasterio.transform.from_origin(left, top, t0.a, -t0.e)






