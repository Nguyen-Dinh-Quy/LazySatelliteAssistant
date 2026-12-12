""" Variables needed for other modules.

Nothing here talks to Earth Engine: the asset IDs are plain strings, so this module can be
imported before ee.Initialize(). Other modules call the getters inside their functions (not at
import), so a value changed with a setter is picked up everywhere.
"""
from pathlib import Path

class Config():

    __HF_REPO_ID__ = 'WindyTheNguyen/camau-s1-s2-gedi'
    __WINDOW_START__ = '07-25'
    __TILE_KM2__ = 10000
    __PIECE_SHAPE__ = 'rectangle'
    __SNAP_DEG__ = 0.1
    __MIN_PIECE_MANGROVE_KM2__ = 10
    __MIN_PIECE_UPLAND_KM2__ = 10
    __MIN_PIECE_WETLAND_KM2__ = 10
    __MAX_EXPORT_KM2__ = 20000

    __MIN_SENSITIVITY__ = 0.95
    __MANGROVE_MIN_FRACTION__ = 1.0
    __UPLAND_TROPICAL_MIN_FRACTION__ = 1.0
    __WETLAND_MIN_FRACTION__ = 1.0
    __S2_MAX_CLOUD__ = 20
    __MAX_SITE_KM2__ = 10000
    __ALLOW_BIG_EXPORTS__ = True
    __S2_BANDS__ = ['B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'B7', 'B8', 'B8A', 'B9', 'B11', 'B12']
    __LANDSAT_BANDS__ = ['B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'B7']
    __CANOPY_BAND__ = 'Canopy height'
    __CANOPY_YEAR__ = 2020 # the ETH global canopy height map only exists for this year
    __EXPORT_TRANSFORM__ = [10, 0, 0, 0, -10, 0]

    __NODATA__ = -9999
    __ID_NODATA__ = 0
    __YEARS__ = [2019, 2020, 2021, 2022, 2023, 2024, 2025]

    # Folder for everything written locally (downloads, merged files, shot_number files, jobs).
    __WORK_DIR__ = Path(__file__).resolve().parent.parent / 'work'
    __ENV_FILE__ = Path(__file__).resolve().parent.parent / '.env'

    GEDI_ID = 'LARSE/GEDI/GEDI04_A_002_MONTHLY'
    GEDI_INDEX_ID = 'LARSE/GEDI/GEDI04_A_002_INDEX'
    S2_ID = 'COPERNICUS/S2_SR_HARMONIZED'
    S1_ID = 'COPERNICUS/S1_GRD'
    WORLDCOVER_ID = 'ESA/WorldCover/v200'
    GAUL = {1: 'FAO/GAUL/2025/level1', 2: 'FAO/GAUL/2025/level2'}
    MAP_YEAR = 2021
    CHECK_EVERY_S = 60
    __COUNTRY__ = 'Indonesia'

    # --- GEE_PROJECT ---
    @classmethod
    def get_gee_project(cls):
        return cls.__GEE_PROJECT__

    @classmethod
    def set_gee_project(cls, value):
        cls.__GEE_PROJECT__ = value

    # --- HF_REPO_ID ---
    @classmethod
    def get_hf_repo_id(cls):
        return cls.__HF_REPO_ID__

    @classmethod
    def set_hf_repo_id(cls, value):
        cls.__HF_REPO_ID__ = value

    # --- YEARS ---
    @classmethod
    def get_years(cls):
        return list(cls.__YEARS__)

    @classmethod
    def set_years(cls, value):
        cls.__YEARS__ = list(value)

    # --- WINDOW_START ---
    @classmethod
    def get_window_start(cls):
        return cls.__WINDOW_START__

    @classmethod
    def set_window_start(cls, value):
        cls.__WINDOW_START__ = value

    # --- TILE_KM2 ---
    @classmethod
    def get_tile_km2(cls):
        return cls.__TILE_KM2__

    @classmethod
    def set_tile_km2(cls, value):
        cls.__TILE_KM2__ = value

    # --- PIECE_SHAPE ---
    @classmethod
    def get_piece_shape(cls):
        return cls.__PIECE_SHAPE__

    @classmethod
    def set_piece_shape(cls, value):
        cls.__PIECE_SHAPE__ = value

    # --- SNAP_DEG ---
    @classmethod
    def get_snap_deg(cls):
        return cls.__SNAP_DEG__

    @classmethod
    def set_snap_deg(cls, value):
        cls.__SNAP_DEG__ = value

    # --- MIN_PIECE_MANGROVE_KM2 ---
    @classmethod
    def get_min_piece_mangrove_km2(cls):
        return cls.__MIN_PIECE_MANGROVE_KM2__

    @classmethod
    def set_min_piece_mangrove_km2(cls, value):
        cls.__MIN_PIECE_MANGROVE_KM2__ = value

    @classmethod
    def get_min_piece_upland_km2(cls):
        return cls.__MIN_PIECE_UPLAND_KM2__

    @classmethod
    def set_min_piece_upland_km2(cls, value):
        cls.__MIN_PIECE_UPLAND_KM2__ = value

    @classmethod
    def get_min_piece_wetland_km2(cls):
        return cls.__MIN_PIECE_WETLAND_KM2__

    @classmethod
    def set_min_piece_wetland_km2(cls, value):
        cls.__MIN_PIECE_WETLAND_KM2__ = value

    # --- MAX_EXPORT_KM2 ---
    @classmethod
    def get_max_export_km2(cls):
        return cls.__MAX_EXPORT_KM2__

    @classmethod
    def set_max_export_km2(cls, value):
        cls.__MAX_EXPORT_KM2__ = value

    # --- MIN_SENSITIVITY ---
    @classmethod
    def get_min_sensitivity(cls):
        return cls.__MIN_SENSITIVITY__

    @classmethod
    def set_min_sensitivity(cls, value):
        cls.__MIN_SENSITIVITY__ = value

    # --- MANGROVE_MIN_FRACTION ---
    @classmethod
    def get_mangrove_min_fraction(cls):
        return cls.__MANGROVE_MIN_FRACTION__

    @classmethod
    def set_mangrove_min_fraction(cls, value):
        cls.__MANGROVE_MIN_FRACTION__ = value

    @classmethod
    def get_upland_min_fraction(cls):
        return cls.__UPLAND_TROPICAL_MIN_FRACTION__

    @classmethod
    def set_upland_min_fraction(cls, value):
        cls.__UPLAND_TROPICAL_MIN_FRACTION__ = value

    @classmethod
    def get_wetland_min_fraction(cls):
        return cls.__WETLAND_MIN_FRACTION__

    @classmethod
    def set_wetland_min_fraction(cls, value):
        cls.__WETLAND_MIN_FRACTION__ = value

    # --- S2_MAX_CLOUD ---
    @classmethod
    def get_s2_max_cloud(cls):
        return cls.__S2_MAX_CLOUD__

    @classmethod
    def set_s2_max_cloud(cls, value):
        cls.__S2_MAX_CLOUD__ = value

    # --- MAX_SITE_KM2 ---
    @classmethod
    def get_max_site_km2(cls):
        return cls.__MAX_SITE_KM2__

    @classmethod
    def set_max_site_km2(cls, value):
        cls.__MAX_SITE_KM2__ = value

    # --- ALLOW_BIG_EXPORTS ---
    @classmethod
    def get_allow_big_exports(cls):
        return cls.__ALLOW_BIG_EXPORTS__

    @classmethod
    def set_allow_big_exports(cls, value):
        cls.__ALLOW_BIG_EXPORTS__ = value

    # --- S2_BANDS ---
    @classmethod
    def get_s2_bands(cls):
        return list(cls.__S2_BANDS__)

    @classmethod
    def set_s2_bands(cls, value):
        cls.__S2_BANDS__ = list(value)

    @classmethod
    def get_landsat_bands(cls):
        return list(cls.__LANDSAT_BANDS__)

    @classmethod
    def set_landsat_bands(cls, value):
        cls.__LANDSAT_BANDS__ = list(value)

    # --- BAND / MASK OPTIONS ---
    @classmethod
    def get_band_options(cls):
        # satellites build_dataset knows, in the order their bands are stacked
        return ['Sentinel-2', 'Sentinel-1', 'Landsat', cls.get_canopy_band(), 'DEM']

    @classmethod
    def get_band_codes(cls):
        # short codes used in file and folder names
        return {'Sentinel-2': 'S2', 'Sentinel-1': 'S1', 'Landsat': 'L8', cls.get_canopy_band(): 'CH', 'DEM': 'DEM'}

    @classmethod
    def get_mask_options(cls):
        return ['Mangrove', 'Wetland', 'Upland Tropical']

    @classmethod
    def get_mask_worldcover_classes(cls):
        # ESA WorldCover class each mask keeps
        return {'Mangrove': 95, 'Wetland': 90, 'Upland Tropical': 10}

    @classmethod
    def get_mask_codes(cls):
        # Mangrove has no code so the original S1_S2_GEDI names stay unchanged
        return {'Mangrove': '', 'Wetland': 'Wetland', 'Upland Tropical': 'UplandTropical'}

    # --- CANOPY_BAND / CANOPY_YEAR ---
    @classmethod
    def get_canopy_band(cls):
        return cls.__CANOPY_BAND__

    @classmethod
    def get_canopy_year(cls):
        return cls.__CANOPY_YEAR__

    # --- EXPORT_TRANSFORM ---
    @classmethod
    def get_export_transform(cls):
        return list(cls.__EXPORT_TRANSFORM__)

    @classmethod
    def set_export_transform(cls, value):
        cls.__EXPORT_TRANSFORM__ = list(value)

    # --- NODATA ---
    @classmethod
    def get_nodata(cls):
        return cls.__NODATA__

    @classmethod
    def set_nodata(cls, value):
        cls.__NODATA__ = value

    # --- ID_NODATA ---
    @classmethod
    def get_id_nodata(cls):
        return cls.__ID_NODATA__

    @classmethod
    def set_id_nodata(cls, value):
        cls.__ID_NODATA__ = value

    @classmethod
    def set_country(cls, country):
        cls.__COUNTRY__ = country

    @classmethod
    def get_country(cls):
        return cls.__COUNTRY__

    # --- WORK_DIR ---
    @classmethod
    def get_work_dir(cls):
        return Path(cls.__WORK_DIR__)

    @classmethod
    def set_work_dir(cls, value):
        cls.__WORK_DIR__ = Path(value)

    @classmethod
    def get_env_path(cls):
        return Path(cls.__ENV_FILE__)

    @classmethod
    def set_env_path(cls, value):
        cls.__ENV_FILE__ = Path(value)

    @classmethod
    def get_expected_bands(cls, list_sats: list[str] = ('Sentinel-2', 'Sentinel-1')):
        # band names build_dataset gives each satellite, in the order chosen, with GEDI always last
        names = {'Sentinel-2': [f'S2_{b}' for b in cls.get_s2_bands()],
                 'Sentinel-1': ['S1_VV', 'S1_VH'],
                 'Landsat': [f'LANDSAT_{b}' for b in cls.get_landsat_bands()],
                 cls.get_canopy_band(): ['ETHCanopyHeight'],
                 'DEM': ['COPERNICUS_DEM']}
        bands = []
        for sat in list_sats:
            if sat not in names:
                raise ValueError(f'unknown satellite {sat}')
            bands += names[sat]
        return bands + ['GEDI_AGBD']