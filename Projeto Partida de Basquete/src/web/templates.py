"""Jinja2 Templates configuration."""

from fastapi.templating import Jinja2Templates
from jinja2 import Environment, FileSystemLoader

# Simple cache that converts unhashable keys to strings
class StringKeyCache(dict):
    """Simple dict that converts unhashable keys to strings."""

    def _make_key(self, key):
        return str(key)

    def __getitem__(self, key):
        return super().__getitem__(self._make_key(key))

    def __setitem__(self, key, value):
        super().__setitem__(self._make_key(key), value)

    def __contains__(self, key):
        return super().__contains__(self._make_key(key))

    def get(self, key, default=None):
        return super().get(self._make_key(key), default)

    def __delitem__(self, key):
        super().__delitem__(self._make_key(key))

    def setdefault(self, key, default=None):
        return super().setdefault(self._make_key(key), default)


# Create Jinja2 environment with custom cache
env = Environment(
    loader=FileSystemLoader("src/web/templates"),
    auto_reload=True,
    cache_size=0,  # Disable built-in cache
)

# Replace the cache with our custom dict
env.cache = StringKeyCache()

templates = Jinja2Templates(directory="src/web/templates")
templates.env = env