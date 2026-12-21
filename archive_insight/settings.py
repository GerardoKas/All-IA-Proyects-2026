import json
import os

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(APP_DIR, "archive_insight_config.json")


def load_settings():
    """Devuelve el dict completo de configuracion (vacio si no existe o falla)."""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_settings(section, values):
    """Guarda 'values' bajo 'section' sin pisar las demas secciones."""
    try:
        data = load_settings()
        data[section] = values
        with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass
