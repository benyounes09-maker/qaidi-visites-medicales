"""
modules/tournee/geodata.py
Géocodage parallèle avec retry, backoff exponentiel et cache thread-safe.
"""
import json
import math
import time
import os
import threading
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from core.logger import log

_CACHE_PATH  = os.path.join(os.path.dirname(__file__), "..", "..", "data", "geocache.json")
_cache_lock  = threading.Lock()
_MAX_WORKERS = 5
_TIMEOUT     = 8
_RETRIES     = 3
_BACKOFF     = 1.5


# ── Cache ─────────────────────────────────────────────────────────────────────

def _load_cache():
    if os.path.exists(_CACHE_PATH):
        try:
            with open(_CACHE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, ValueError):
            return {}
    return {}


def _save_cache(cache):
    os.makedirs(os.path.dirname(_CACHE_PATH), exist_ok=True)
    with open(_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


_mem_cache = None

def _get_mem_cache():
    global _mem_cache
    if _mem_cache is None:
        with _cache_lock:
            if _mem_cache is None:
                _mem_cache = _load_cache()
    return _mem_cache


def _cache_set(cle, valeur):
    cache = _get_mem_cache()
    with _cache_lock:
        cache[cle] = valeur
        _save_cache(cache)


# ── Géocodage unitaire ────────────────────────────────────────────────────────

def geocoder_ville(nom_ville, pays="Maroc"):
    """Retourne (lat, lon) ou None. Retry avec backoff exponentiel."""
    cle   = f"{nom_ville}|{pays}"
    cache = _get_mem_cache()

    if cle in cache:
        return cache[cle]

    query = urllib.parse.quote(f"{nom_ville}, {pays}")
    url   = f"https://nominatim.openstreetmap.org/search?q={query}&format=json&limit=1"
    req   = urllib.request.Request(url, headers={"User-Agent": "Qaidi-VisitesMedicales/3.3"})

    for tentative in range(_RETRIES):
        try:
            with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
                results = json.loads(resp.read().decode())
            if results:
                coord = (float(results[0]["lat"]), float(results[0]["lon"]))
                _cache_set(cle, coord)
                return coord
            else:
                _cache_set(cle, None)
                return None
        except Exception as e:
            attente = _BACKOFF ** tentative
            if tentative < _RETRIES - 1:
                log.warning(f"Geocodage {nom_ville} tentative {tentative+1}/{_RETRIES} dans {attente:.1f}s ({e})")
                time.sleep(attente)
            else:
                log.error(f"Geocodage {nom_ville} echoue apres {_RETRIES} tentatives : {e}")
                return None


# ── Géocodage parallèle ───────────────────────────────────────────────────────

def geocoder_secteurs(secteurs, pays="Maroc", callback=None):
    """
    Géocode en parallèle (max _MAX_WORKERS threads).
    Villes en cache résolues sans requête réseau.
    """
    coords      = {}
    cache       = _get_mem_cache()
    total       = len(secteurs)
    idx_counter = [0]
    a_geocoder  = []

    for s in secteurs:
        cle = f"{s}|{pays}"
        if cle in cache:
            coords[s] = cache[cle]
            idx_counter[0] += 1
            if callback:
                callback(s, idx_counter[0], total)
        else:
            a_geocoder.append(s)

    if not a_geocoder:
        return coords

    log.info(f"Geocodage reseau : {len(a_geocoder)} lieux ({total - len(a_geocoder)} depuis cache)")

    lock = threading.Lock()

    def _geocoder_un(ville):
        result = geocoder_ville(ville, pays)
        with lock:
            coords[ville] = result
            idx_counter[0] += 1
            idx = idx_counter[0]
        if callback:
            callback(ville, idx, total)
        time.sleep(1.0 / _MAX_WORKERS)
        return ville, result

    with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as executor:
        futures = {executor.submit(_geocoder_un, v): v for v in a_geocoder}
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as e:
                ville = futures[future]
                log.error(f"Thread geocodage {ville} : {e}")
                coords[ville] = None

    trouves = sum(1 for v in coords.values() if v is not None)
    log.info(f"Geocodage termine : {trouves}/{total} lieux localises")
    return coords


# ── Distance ──────────────────────────────────────────────────────────────────

def distance_km(coord1, coord2):
    """Distance Haversine en km."""
    if coord1 is None or coord2 is None:
        return float('inf')
    lat1, lon1 = math.radians(coord1[0]), math.radians(coord1[1])
    lat2, lon2 = math.radians(coord2[0]), math.radians(coord2[1])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    return 6371 * 2 * math.asin(math.sqrt(a))


_distance_cache = {}

def distance_km_cached(coord1, coord2):
    """distance_km avec cache mémoire."""
    if coord1 is None or coord2 is None:
        return float('inf')
    key = (coord1, coord2) if coord1 <= coord2 else (coord2, coord1)
    if key not in _distance_cache:
        _distance_cache[key] = distance_km(coord1, coord2)
    return _distance_cache[key]


def matrice_distances(secteurs, coords):
    """Retourne {(s1, s2): distance_km} avec cache."""
    matrice = {}
    for i, s1 in enumerate(secteurs):
        for s2 in secteurs[i:]:
            d = distance_km_cached(coords.get(s1), coords.get(s2))
            matrice[(s1, s2)] = d
            matrice[(s2, s1)] = d
    return matrice
