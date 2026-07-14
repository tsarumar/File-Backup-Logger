import os
import json


class ConfigManager:
    """
    Loads and saves user preferences from a small JSON file next to the app.
    Keeps things simple: source, destination, zip on/off, interval in minutes.
    """

    DEFAULTS = {
        "source": "",
        "destination": "",
        "zip": False,
        "interval_minutes": 0,   # 0 means "don't run automatically"
    }

    def __init__(self, path="config.json"):
        self.path = path
        self.data = dict(self.DEFAULTS)
        self.load()

    def load(self):
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            # merge into defaults so missing keys stay valid
            for k, v in loaded.items():
                if k in self.DEFAULTS:
                    self.data[k] = v
        except (json.JSONDecodeError, OSError):
            # corrupted file, ignore and keep defaults
            self.data = dict(self.DEFAULTS)

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2)
        except OSError:
            pass

    # convenience wrappers so callers don't touch .data directly
    def get(self, key):
        return self.data.get(key, self.DEFAULTS.get(key))

    def set(self, key, value):
        if key in self.DEFAULTS:
            self.data[key] = value
