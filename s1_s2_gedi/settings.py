""" Configure personal settings to use an alternative for default Config constants """
from pathlib import Path
from dotenv import set_key, unset_key, dotenv_values
from .config import Config

class PersonalSettings:
    __SETTINGS_ENV_FILE__ = Path(__file__).resolve().parent.parent / 'settings.env'

    # key in settings.env -> Config getter that supplies the default
    DEFAULTS = {
        'S2_MAX_CLOUD': Config.get_s2_max_cloud,
        'MIN_SENSITIVITY': Config.get_min_sensitivity,
        'MANGROVE_MIN_FRACTION': Config.get_mangrove_min_fraction,
        'UPLAND_MIN_FRACTION': Config.get_upland_min_fraction,
        'WETLAND_MIN_FRACTION': Config.get_wetland_min_fraction,
        'MAX_SITE_KM2': Config.get_max_site_km2,
        'TILE_KM2': Config.get_tile_km2,
        'MIN_PIECE_MANGROVE_KM2': Config.get_min_piece_mangrove_km2,
        'MIN_PIECE_WETLAND_KM2': Config.get_min_piece_wetland_km2,
        'MIN_PIECE_UPLAND_KM2': Config.get_min_piece_upland_km2,
    }

    @classmethod
    def get_settings_path(cls) -> Path:
        return cls.__SETTINGS_ENV_FILE__

    @classmethod
    def get(cls, key: str) -> float:
        """Value saved in settings.env as a float, or the Config default if none is saved."""
        path = cls.__SETTINGS_ENV_FILE__
        saved = dotenv_values(path).get(key) if path.exists() else None
        if saved in (None, ''):
            return float(cls.DEFAULTS[key]())
        return float(saved)

    @classmethod
    def set(cls, key: str, value: float):
        if key not in cls.DEFAULTS:
            raise KeyError(f'Unknown setting {key}')
        cls.__SETTINGS_ENV_FILE__.touch(exist_ok = True)
        set_key(cls.__SETTINGS_ENV_FILE__, key, str(float(value)), quote_mode = 'never')

    @classmethod
    def reset(cls):
        """Remove every saved value so the Config defaults are used again."""
        path = cls.__SETTINGS_ENV_FILE__
        if path.exists():
            for key in dotenv_values(path):
                unset_key(path, key)

    @classmethod
    def get_s2_max_cloud(cls) -> float: return cls.get('S2_MAX_CLOUD')
    @classmethod
    def get_min_sensitivity(cls) -> float: return cls.get('MIN_SENSITIVITY')
    @classmethod
    def get_mangrove_min_fraction(cls) -> float: return cls.get('MANGROVE_MIN_FRACTION')
    @classmethod
    def get_upland_min_fraction(cls) -> float: return cls.get('UPLAND_MIN_FRACTION')
    @classmethod
    def get_wetland_min_fraction(cls) -> float: return cls.get('WETLAND_MIN_FRACTION')
    @classmethod
    def get_max_site_km2(cls) -> float: return cls.get('MAX_SITE_KM2')
    @classmethod
    def get_tile_km2(cls) -> float: return cls.get('TILE_KM2')
    @classmethod
    def get_min_piece_mangrove_km2(cls) -> float: return cls.get('MIN_PIECE_MANGROVE_KM2')
    @classmethod
    def get_min_piece_wetland_km2(cls) -> float: return cls.get('MIN_PIECE_WETLAND_KM2')
    @classmethod
    def get_min_piece_upland_km2(cls) -> float: return cls.get('MIN_PIECE_UPLAND_KM2')

    @classmethod
    def set_s2_max_cloud(cls, value: float): cls.set('S2_MAX_CLOUD', value)
    @classmethod
    def set_min_sensitivity(cls, value: float): cls.set('MIN_SENSITIVITY', value)
    @classmethod
    def set_mangrove_min_fraction(cls, value: float): cls.set('MANGROVE_MIN_FRACTION', value)
    @classmethod
    def set_upland_min_fraction(cls, value: float): cls.set('UPLAND_MIN_FRACTION', value)
    @classmethod
    def set_wetland_min_fraction(cls, value: float): cls.set('WETLAND_MIN_FRACTION', value)
    @classmethod
    def set_max_site_km2(cls, value: float): cls.set('MAX_SITE_KM2', value)
    @classmethod
    def set_tile_km2(cls, value: float): cls.set('TILE_KM2', value)
    @classmethod
    def set_min_piece_mangrove_km2(cls, value: float): cls.set('MIN_PIECE_MANGROVE_KM2', value)
    @classmethod
    def set_min_piece_wetland_km2(cls, value: float): cls.set('MIN_PIECE_WETLAND_KM2', value)
    @classmethod
    def set_min_piece_upland_km2(cls, value: float): cls.set('MIN_PIECE_UPLAND_KM2', value)
