"""
Shared file-based cache for flight data between agents.

Collector writes results here; Analyst tools read from here.
"""

import json
import os
import tempfile

_CACHE_DIR = os.path.join(tempfile.gettempdir(), "flight_analyst_cache")
_CACHE_FILE = os.path.join(_CACHE_DIR, "collected_flights.json")


def write_cache(data: dict) -> str:
    """Write collected flight data to cache file.

    Returns:
        str: Path to the cache file.
    """
    os.makedirs(_CACHE_DIR, exist_ok=True)
    with open(_CACHE_FILE, "w") as f:
        json.dump(data, f)
    return _CACHE_FILE


def read_cache() -> list[dict]:
    """Read flight offers from cache file.

    Returns:
        list[dict]: List of flight offer dicts, or empty list if cache missing.
    """
    if not os.path.exists(_CACHE_FILE):
        return []
    with open(_CACHE_FILE) as f:
        data = json.load(f)
    return data.get("offers", [])


def clear_cache() -> None:
    """Delete the cache file so stale data is never read."""
    if os.path.exists(_CACHE_FILE):
        os.remove(_CACHE_FILE)


def get_cache_path() -> str:
    """Return the cache file path."""
    return _CACHE_FILE
