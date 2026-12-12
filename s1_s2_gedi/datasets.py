"""" Preparing the dataset according to the Site specifications. """
import ee, re, math, json
import pandas as pd
from datetime import date, timedelta
from .regions import Site
from .config import Config
from .naming import window, tiling_file
from .regioninfo import RegionInfo
from .settings import PersonalSettings as PS

# First 2 functions return modified images based on criteria
def prepare_s2(image: ee.Image) -> ee.Image:
    scl = image.select('SCL')
    clear = (scl.neq(0).And(scl.neq(1)).And(scl.neq(3)).And(scl.neq(8))
             .And(scl.neq(9)).And(scl.neq(10)).And(scl.neq(11)))
    return image.updateMask(clear).select(Config.get_s2_bands()).divide(10000).resample('bilinear')

def prepare_landsat(image: ee.Image) -> ee.Image:
    qa = image.select('QA_PIXEL')
    cloud_shadow_bitmask = (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5)
    mask = qa.bitwiseAnd(cloud_shadow_bitmask).eq(0)
    return image.updateMask(mask)


def gedi_quality(image: ee.Image) -> ee.Image:
    min_sensitivity = PS.get_min_sensitivity()
    return (image.select('l4_quality_flag').eq(1)
            .And(image.select('degrade_flag').eq(0))
            .And(image.select('sensitivity').gte(min_sensitivity))
            .And(image.select('agbd').gte(0)))

def worldcover() -> ee.Image:
    return ee.ImageCollection(Config.WORLDCOVER_ID).first().select('Map')

def gedi_projection(aoi: ee.Geometry) -> ee.Projection:
    return ee.ImageCollection(Config.GEDI_ID).filterBounds(aoi).first().projection()

# Mask functions

def mangrove_ok(gedi_proj: ee.Projection) -> ee.Image:
    return (worldcover().eq(95).unmask(0)
            .reduceResolution(reducer = ee.Reducer.mean(), maxPixels = 1024)
            .reproject(crs = gedi_proj)
            .gte(PS.get_mangrove_min_fraction() - 1e-6))

def upland_tropical_ok(gedi_proj: ee.Projection) -> ee.Image:
    return (worldcover().eq(10).unmask(0)
            .reduceResolution(reducer = ee.Reducer.mean(), maxPixels = 1024)
            .reproject(crs = gedi_proj)
            .gte(PS.get_upland_min_fraction() - 1e-6))

def wetland_ok(gedi_proj: ee.Projection) -> ee.Image:
    return (worldcover().eq(90).unmask(0)
            .reduceResolution(reducer = ee.Reducer.mean(), maxPixels = 1024)
            .reproject(crs = gedi_proj)
            .gte(PS.get_wetland_min_fraction() - 1e-6))

# Band functions

def build_s2(site: Site, aoi: ee.Geometry, start: str, end: str) -> ee.Image:
    return (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(aoi).filterDate(start, end)
          .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', site.get_cloud_limit())).map(prepare_s2)
          .median().rename(['S2_' + b for b in Config.get_s2_bands()]).clip(aoi))

def build_s1(aoi: ee.Geometry, start: str, end: str) -> ee.Image:
    return (ee.ImageCollection('COPERNICUS/S1_GRD').filterBounds(aoi).filterDate(start, end)
              .filter(ee.Filter.eq('instrumentMode', 'IW'))
              .filter(ee.Filter.eq('orbitProperties_pass', 'ASCENDING'))
              .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV'))
              .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'))
              .select(['VV', 'VH']).map(lambda img: img.resample('bilinear'))
              .median().rename(['S1_VV', 'S1_VH']).clip(aoi))

def build_canopy(aoi: ee.Geometry) -> ee.Image:
    '''If used, years have to be changed to only 2020'''
    return (ee.Image('users/nlang/ETH_GlobalCanopyHeight_2020_10m_v1')
            .rename('ETHCanopyHeight').clip(aoi))

def build_landsat(site: Site, aoi: ee.Geometry, start: str, end: str) -> ee.Image:
    return (ee.ImageCollection('LANDSAT/LC08/C02/T1_L2').filterBounds(aoi).filterDate(start, end)
               .filter(ee.Filter.lt('CLOUD_COVER', site.get_cloud_limit())).map(prepare_landsat)
               .select(['SR_' + b for b in Config.get_landsat_bands()])
               .median().rename(['LANDSAT_' + b for b in Config.get_landsat_bands()]).clip(aoi))

def build_dem(aoi: ee.Geometry) -> ee.Image:
    dem_col = ee.ImageCollection("COPERNICUS/DEM/GLO30").filterBounds(aoi).select('DEM')
    return (dem_col.mosaic().setDefaultProjection(dem_col.first().projection())
            .rename('COPERNICUS_DEM').clip(aoi))

def build_dataset(info: RegionInfo, mask_ok: ee.Image, year: int, list_satellites: list[str]) -> ee.Image:

    site, aoi= info.site, info.aoi
    start, end = window(year)
    parts = [] # collected separately: starting from ee.Image() would add an empty 'constant' band
    for sat in list_satellites:
        if sat == 'Sentinel-1':
            parts.append(build_s1(aoi, start, end))
        elif sat == 'Sentinel-2':
            parts.append(build_s2(site, aoi, start, end))
        elif sat == 'Canopy height':
            parts.append(build_canopy(aoi))
        elif sat == 'Landsat':
            parts.append(build_landsat(site, aoi, start, end))
        elif sat == 'DEM':
            parts.append(build_dem(aoi))
    gedi = (ee.ImageCollection(Config.GEDI_ID).filterBounds(aoi).filterDate(start, end)
            .map(lambda im: im.select('agbd').updateMask(gedi_quality(im)).updateMask(mask_ok))
            .sort('system:time_start').mosaic().rename('GEDI_AGBD').clip(aoi))
    return ee.Image.cat(parts + [gedi]).toFloat().clip(aoi)


def raster_pixels(info: RegionInfo, mask_ok: ee.Image, year: int) -> pd.DataFrame:
    # Every GEDI pixel of the same mosaic, with its 25 m cell (pixel units), agbd, beam and delta_time.
    aoi, proj = info.aoi, info.gedi_proj
    start, end = window(year)
    mosaic = (ee.ImageCollection(Config.GEDI_ID).filterBounds(aoi).filterDate(start, end)
              .map(lambda im: im.select(['agbd', 'beam', 'delta_time']).updateMask(gedi_quality(im)).updateMask(mask_ok))
              .sort('system:time_start').mosaic())
    cols = ['px', 'py', 'agbd', 'beam', 'delta_time']
    samples = (mosaic.addBands(ee.Image.pixelCoordinates(proj).rename(['px', 'py']))
               .sample(region=aoi.buffer(100), projection=proj, geometries=False, tileScale=4))
    rows = samples.reduceColumns(ee.Reducer.toList(len(cols)), cols).get('list').getInfo()
    return pd.DataFrame(rows, columns=cols)


def granule_date(table_id) -> date:
    m = re.search(r'GEDI04_A_(\d{4})(\d{3})', table_id)
    return date(int(m.group(1)), 1, 1) + timedelta(days=int(m.group(2)) - 1)


def table_shots(info: RegionInfo, year: int) -> pd.DataFrame:
    # Quality-filtered shots from the point table, shot_number kept as text.
    aoi, tables = info.aoi, info.tables
    start, end = (date.fromisoformat(d) for d in window(year))
    ids = [t for t in tables if start - timedelta(days=1) <= granule_date(t) <= end]
    cols_out = ['shot_number', 'beam', 'delta_time', 'agbd_table', 'sx', 'sy']
    if not ids:
        return pd.DataFrame(columns=cols_out)
    shots = (ee.FeatureCollection([ee.FeatureCollection(t) for t in ids]).flatten()
             .filterBounds(aoi.buffer(100))
             .filter(ee.Filter.eq('l4_quality_flag', 1)).filter(ee.Filter.eq('degrade_flag', 0))
             .filter(ee.Filter.gte('sensitivity', PS.get_min_sensitivity())).filter(ee.Filter.gte('agbd', 0)))

    def with_xy(f: ee.Feature) -> ee.Feature:
        xy = f.geometry().transform(info.crs, 0.01).coordinates() # Can swap with info.gedi_proj, but it likely gives grid units, this gives meters
        return f.set({'sx': xy.get(0), 'sy': xy.get(1)})
    cols = ['shot_number', 'beam', 'delta_time', 'agbd', 'sx', 'sy']
    rows = shots.map(with_xy).reduceColumns(ee.Reducer.toList(len(cols)), cols).get('list').getInfo()
    df = pd.DataFrame(rows, columns=cols_out)
    df['shot_number'] = df['shot_number'].astype(str)
    return df


def _geometry_from_spec(spec: dict) -> tuple[ee.Geometry, str]:

    t = spec['type']
    if t == 'asset':
        return ee.FeatureCollection(spec['id']).geometry(), f"asset {spec['id']}"
    if t == 'bbox':
        return ee.Geometry.Rectangle(spec['coords']), f"rectangle {spec['coords']}"
    if t == 'polygon':
        return ee.Geometry.Polygon(spec['coords']), 'polygon from coordinates'
    if t == 'gaul' and 'keywords' in spec:
        GAUL = Config.GAUL
        lvl = spec['level']
        units = ee.FeatureCollection(GAUL[lvl]).filter(ee.Filter.eq('GAUL0_NAME', spec['country']))
        names = units.aggregate_array(f'GAUL{lvl}_NAME').distinct().getInfo()
        members = sorted(n for n in names if any(k.lower() in n.lower() for k in spec['keywords']))
        if not members:
            raise ValueError(f"No GAUL level {lvl} unit of {spec['country']} contains {spec['keywords']}")
        return (units.filter(ee.Filter.inList(f'GAUL{lvl}_NAME', members)).geometry(),
                f"GAUL 2025 level {lvl}, {len(members)} units: {', '.join(members)}")
    if t == 'gaul':
        GAUL = Config.GAUL
        lvl = spec['level']
        fc = (ee.FeatureCollection(GAUL[lvl]).filter(ee.Filter.eq('GAUL0_NAME', spec['country']))
                .filter(ee.Filter.eq(f'GAUL{lvl}_NAME', spec['name'])))
        n = fc.size().getInfo()
        if n:
            return fc.geometry(), f"GAUL 2025 level {lvl}: {spec['name']} ({n} feature(s))"
        similar = (ee.FeatureCollection(GAUL[lvl]).filter(ee.Filter.eq('GAUL0_NAME', spec['country']))
                    .filter(ee.Filter.stringContains(f'GAUL{lvl}_NAME', spec.get('search', spec['name'])))
                    .aggregate_array(f'GAUL{lvl}_NAME').distinct().getInfo())
        print(f"'{spec['name']}' not in GAUL level {lvl}. Similar names: {similar or 'none'}")
        if 'fallback_bbox' in spec:
            return ee.Geometry.Rectangle(spec['fallback_bbox']), f"rectangle (fallback) {spec['fallback_bbox']}"
        raise ValueError('No boundary found; set a bbox or polygon for this region.')


def resolve_aoi(site: Site, PIECE_SHAPE: str = Config.get_piece_shape()) -> tuple[ee.Geometry, str]:
    
    spec = site.aoi
    t = spec['type']
    if t == 'piece':
        rect = ee.Geometry.Rectangle(spec['coords'])
        if PIECE_SHAPE == 'rectangle':
            return rect, f"piece of {site.parent}: rectangle {spec['coords']}"
        parent_geom = _geometry_from_spec(site.parent_aoi)[0]
        return (parent_geom.intersection(rect, ee.ErrorMargin(100)),
                f"piece of {site.parent}: {spec['coords']} cut to the {site.parent} boundary")
    elif t in ['asset', 'bbox', 'polygon', 'gaul']:
        return _geometry_from_spec(spec)
    raise ValueError(f'Unknown aoi type {t!r}')

def describe(site: Site) -> RegionInfo:

    aoi, how = resolve_aoi(site)

    if ee.ImageCollection(Config.GEDI_ID).filterBounds(aoi).size().getInfo() == 0: # When the site doesn't have GEDI coverage, which makes gedi_projection's first() return nothing
        raise ValueError(f'No GEDI data over site {site.name}')
    gedi_proj = gedi_projection(aoi = aoi)
    result = ee.Dictionary({'gedi_proj' : gedi_proj,
                            'tables' : ee.FeatureCollection(Config.GEDI_INDEX_ID).
                            filterBounds(aoi).aggregate_array('table_id'),
                            'area' : aoi.area(1000).divide(1e6)}).getInfo()
    crs, gx = result['gedi_proj']['crs'], result['gedi_proj']['transform']
    area = result['area'] # Will be smaller than the bbox if site is clipped to region boundary

    if not (re.fullmatch(r'EPSG:32[67]\d\d', crs) and abs(gx[0] - 25) < 1e-9 and abs(gx[4] + 25) < 1e-9):
        raise ValueError(f'Site {site.name} has invalid CRS and/or transform values: crs={crs}, x_scale={gx[0]}, y_scale={gx[4]}')
    
    return RegionInfo(site = site, aoi = aoi, how = how,
                      gedi_proj = gedi_proj, crs = crs,
                      gx = gx, tables = result['tables'],
                      area_km2 = area)


def file_dims(info: RegionInfo, n_bands: int) -> list[int] | None:
    # smallest fileDimensions box (multiples of 256 px) that holds the region; None if over 16 GiB -> tiles
    aoi = info.aoi
    ring = aoi.bounds(1).transform(ee.Projection(info.crs), 1).coordinates().get(0).getInfo()
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    w = (math.ceil((max(xs) - min(xs)) / 10 / 256) + 1) * 256
    h = (math.ceil((max(ys) - min(ys)) / 10 / 256) + 1) * 256
    return [w, h] if w * h * n_bands * 4 < 2 ** 34 else None

def gedi_pixel_counts(info: RegionInfo, mask_ok: ee.Image):
    # usable GEDI pixels (quality + 100% mangrove) per year, same rules as band 15, one Earth Engine request
    aoi = info.aoi
    counts = {}
    for y in Config.get_years():
        start, end = window(y)
        m = (ee.ImageCollection(Config.GEDI_ID).filterBounds(aoi).filterDate(start, end)
             .map(lambda im: im.select('agbd').updateMask(gedi_quality(im)).updateMask(mask_ok)).mosaic())
        counts[str(y)] = m.reduceRegion(reducer=ee.Reducer.count(), geometry=aoi, crs=info.crs,
                                        crsTransform=info.gx, maxPixels=1e10, tileScale=4).get('agbd', 0)
    return {y: int(v or 0) for y, v in ee.Dictionary(counts).getInfo().items()}

def piece_bbox(meta: dict[str, object], k: int) -> list[float]:
    row, col = divmod(k - 1, meta['nx'])
    return [round(meta['W'] + col * meta['dlon'], 6), round(meta['N'] - (row + 1) * meta['dlat'], 6),
            round(meta['W'] + (col + 1) * meta['dlon'], 6), round(meta['N'] - row * meta['dlat'], 6)]


def cut_region(site: Site, mask_type: str) -> dict[str, object]:
    '''Cut the site into pieces, keeping those with at least the minimum area of the mask's land cover.'''
    if site.tile_km2 is None:
        raise ValueError(f'Site {site.name} must have a valid TILE_KM2 value')

    min_piece_km2 = {'Mangrove': PS.get_min_piece_mangrove_km2, 'Wetland': PS.get_min_piece_wetland_km2,
                     'Upland Tropical': PS.get_min_piece_upland_km2}[mask_type]()
    cover = mask_type.lower().replace(' ', '_')   # 'mangrove' keeps the keys of tiling files saved before masks existed
    aoi, how = resolve_aoi(site)
    path = tiling_file(site, mask_type)
    params = {'aoi': site.aoi, 'tile_km2': site.tile_km2, 'snap_deg': Config.get_snap_deg(),
              f'min_{cover}_km2': min_piece_km2}
    meta = None
    if path.exists():
        with open(path, encoding = 'utf-8') as f:
            meta = json.load(f)
        if meta['params'] != params:
            meta = None                                   # settings changed: re-cut
    if meta is None:
        ring = aoi.bounds(1000).coordinates().get(0).getInfo()
        lon, lat = [p[0] for p in ring], [p[1] for p in ring]
        s = Config.get_snap_deg()
        W, S = math.floor(min(lon) / s) * s, math.floor(min(lat) / s) * s
        E, N = math.ceil(max(lon) / s) * s, math.ceil(max(lat) / s) * s
        side = math.sqrt(site.tile_km2)
        nx = math.ceil((E - W) * 111.32 * math.cos(math.radians((S + N) / 2)) / side)
        ny = math.ceil((N - S) * 110.57 / side)
        meta = {'region': site.name, 'country': site.country, 'params': params, 'source': how,
                'W': round(W, 6), 'S': round(S, 6), 'E': round(E, 6), 'N': round(N, 6),
                'nx': nx, 'ny': ny, 'dlon': (E - W) / nx, 'dlat': (N - S) / ny, 'pieces': {}}
    km2 = meta['dlon'] * 111.32 * math.cos(math.radians((meta['S'] + meta['N']) / 2)) * meta['dlat'] * 110.57
    print(f"{site.name}: box W{meta['W']} S{meta['S']} E{meta['E']} N{meta['N']} -> {meta['nx']} cols x {meta['ny']} rows, "
          f"piece {meta['dlon']:.4f}° x {meta['dlat']:.4f}° (~{km2:,.0f} km²)")
    cover_img = ee.Image.pixelArea().updateMask(worldcover().eq(Config.get_mask_worldcover_classes()[mask_type]))
    for k in range(1, meta['nx'] * meta['ny'] + 1):
        if str(k) in meta['pieces']:
            continue                                      # already checked in an earlier run
        bbox = piece_bbox(meta, k)
        part = aoi.intersection(ee.Geometry.Rectangle(bbox), ee.ErrorMargin(100))
        area = cover_img.reduceRegion(reducer=ee.Reducer.sum(), geometry=part, scale=100,
                                         maxPixels=1e10, tileScale=4).get('area')
        m = ee.Number(ee.Algorithms.If(area, area, 0)).divide(1e6).getInfo()
        keep = m >= min_piece_km2
        meta['pieces'][str(k)] = {'bbox': bbox, f'{cover}_km2': round(m, 2), 'keep': keep}
        path.parent.mkdir(parents = True, exist_ok = True)
        with open(path, 'w', encoding = 'utf-8') as f:
            json.dump(meta, f, indent=1)                  # saved after every piece, so an interrupted run resumes
        print(f"{site.name}{k}: {bbox} {mask_type.lower()} {m:,.1f} km²{'' if keep else ' -> skipped'}")
    return meta

def pieces_from_meta(meta: dict[str, object], site: Site) -> list[Site]:

    kept = []
    for k, p in meta['pieces'].items():
        if p['keep']:
            kept.append(Site(name=f'{site.name}{k}', country=site.country,
                aoi={'type': 'piece', 'coords': p['bbox']},
                parent=site.name, parent_aoi=site.aoi,
                s2_max_cloud=site.s2_max_cloud))         # tile_km2 stays None: a piece isn't cut again

    return kept        
