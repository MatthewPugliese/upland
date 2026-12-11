"""
UplandScope — For-Sale Finder

Given a collection entry (from collection_tracker.analyze_collections),
finds properties currently listed for sale that would qualify for that
collection and returns them with UPX/USD prices.

A neighborhood or street requirement is answered from the local listings
snapshot. A finished crawl within 36 hours is coverage: an empty list means
nothing matching is listed. Any other stored rows are a partial snapshot.
That answer is labeled, and an empty list is not treated as a finished scan.
A live developers-API scan runs only when the snapshot cannot name the
requirement (no database, no city, or a type other than neighborhood or street).
Results are cached 30 minutes.
"""

import json
import sys
import time
import threading
import concurrent.futures
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
CACHE_DIR = SCRIPT_DIR / "cache"
FORSALE_CACHE_DIR = CACHE_DIR / "forsale"
FORSALE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
FORSALE_CACHE_TTL = 1800  # 30 minutes

# Floor and valuation import this module. The developers client refuses to
# load without its credential, so bind it on a city scan, not at import.
sys.path.insert(0, str(SCRIPT_DIR.parent / "optimizer"))
_UNBOUND = object()
upland_get = _UNBOUND
_search_city_by_street = _UNBOUND
_street_to_search_term = _UNBOUND


def _developer(attr):
    current = globals()[attr]
    if current is not _UNBOUND:
        return current
    import neighborhood_map
    for name in ("upland_get", "_search_city_by_street", "_street_to_search_term"):
        if globals()[name] is _UNBOUND:
            globals()[name] = getattr(neighborhood_map, name)
    return globals()[attr]


SUPPORTABLE_TYPES = {"street_city", "street", "neighborhood_city", "neighborhood", "place"}

import requests as _requests


def _public_api_price(prop_id):
    """
    Fetch listing price + currency from the public Upland API.
    Returns (upx_price, usd_price, currency, owner_username).

    `on_market.currency` ("UPX" or "USD") tells you which field `price` actually
    represents — for a USD listing, `price` holds the *fiat* amount, not a UPX
    price (confirmed empirically: a $5 listing returns price=5, not a UPX figure).
    Reading `price` without checking currency first mislabels USD listings as UPX.
    """
    try:
        r = _requests.get(
            f"https://api.upland.me/properties/{prop_id}",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
        )
        if r.status_code == 200:
            data = r.json()
            on_market = data.get("on_market") or {}
            currency = on_market.get("currency", "")
            price_upx = data.get("price") if currency == "UPX" else None
            price_usd = data.get("price") if currency == "USD" else None
            owner = data.get("owner_username", "")
            return price_upx, price_usd, currency, owner
    except Exception:
        pass
    return None, None, "", None


def _fetch_prices_batch(candidates):
    """Add price fields to a list of for-sale candidate dicts (in-place)."""
    lock = threading.Lock()

    def enrich(prop):
        upx, usd, currency, owner = _public_api_price(prop["id"])
        with lock:
            prop["price_upx"] = upx
            prop["price_usd"] = usd
            prop["currency"] = currency
            prop["owner_username"] = owner
            mint = prop.get("mint_price")
            prop["markup_pct"] = (
                round((upx - mint) / mint * 100, 1)
                if currency == "UPX" and mint and upx is not None
                else None
            )

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(enrich, candidates))

    return candidates


def _cache_file_name(hood_name: str) -> str:
    safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in hood_name).strip().replace(" ", "_")
    return f"{safe}_props_cache.json"


def _pick_cache_name(names, hood_name: str):
    """Match a neighborhood file even when its capitalization differs.

    Requirements are compared in uppercase, so the lookup asks for
    DONGAN_HILLS_props_cache.json. The saved file keeps the neighborhood's
    own capitalization. That is the same path on a case-insensitive disk
    and a miss on the Pi.
    """
    wanted = _cache_file_name(hood_name).lower()
    for name in names:
        if name.lower() == wanted:
            return name
    return None


def _neighborhood_cache_path(hood_name: str):
    folder = CACHE_DIR / "neighborhoods"
    if not folder.is_dir():
        return None
    picked = _pick_cache_name((path.name for path in folder.iterdir() if path.is_file()), hood_name)
    if not picked:
        return None
    return folder / picked


def _load_neighborhood_cache(hood_name: str, allow_unknown: bool = False) -> list:
    """Load the webapp neighborhood property cache.

    The for-sale finder skips a file whose statuses are all Unknown. The
    collection map passes allow_unknown so that file can still be plotted.
    """
    path = _neighborhood_cache_path(hood_name)
    if path is None:
        return []
    with open(path) as f:
        props = json.load(f)
    if allow_unknown:
        return props
    # Only use if statuses are real (not all "Unknown" from precache script)
    known_status = [p for p in props if p.get("status") not in (None, "Unknown")]
    if not known_status:
        return []
    return props


def _get_neighborhood_candidates(parsed_req: dict, city_id: int) -> list:
    """
    Find candidate properties for a neighborhood-based requirement.
    Returns list of {id, address, status, city, neighborhood}.

    KNOWN LIMITATION (found 2026-08-16): the slow path below caps at 30 pages
    (3,000 properties) of a city-wide scan, filtering client-side by
    neighborhood name. Most cities have far more properties than that — e.g.
    Manhattan has ~42,000, Los Angeles-scale cities 300K-560K+ — so for any
    neighborhood without a precached `webapp/cache/neighborhoods/*.json` file
    (the fast path above), this can silently return zero or incomplete
    results if that neighborhood's properties don't happen to fall within the
    scanned page range. There's no server-side neighborhoodId/textSearch
    filter available on this API (tried both, neither works) to fix this
    cheaply — raising the cap doesn't meaningfully help either, since even
    5x the current cap is still <10% coverage for the largest cities. Left
    as a known gap rather than a quick patch; a real fix would need either a
    different API, or precomputing precache files for every neighborhood.
    """
    req_type = parsed_req["type"]

    # --- Determine the neighborhood name and city ID to query ---
    if req_type in ("neighborhood_city", "neighborhood"):
        hood_name = parsed_req.get("neighborhood", "")
    elif req_type == "place":
        hood_name = parsed_req.get("place", "")
    else:
        return []

    # Fast path: try the webapp neighborhood cache
    cached = _load_neighborhood_cache(hood_name)
    if cached:
        return cached

    # Slow path: scan city from developers API, filter by neighborhood name
    if not city_id:
        return []

    print(f"[forsale] Scanning city {city_id} for neighborhood '{hood_name}'...")
    found = []
    hood_upper = hood_name.upper()
    get = _developer("upland_get")
    first = get("/properties", {"cityId": city_id, "currentPage": 1, "pageSize": 100})
    total = first.get("totalResults") or 0
    max_pages = min(30, -(-total // 100))  # cap at 3000 props to avoid slow scans

    for p in first.get("results", []):
        nh = ((p.get("neighborhood") or {}).get("name") or "").upper()
        # A blank neighborhood (landmark/locked properties like Governors Island have
        # none at all) is trivially "in" every string — must not match anything.
        if nh and (hood_upper in nh or nh in hood_upper):
            found.append(p)

    for page in range(2, max_pages + 1):
        data = get("/properties", {"cityId": city_id, "currentPage": page, "pageSize": 100})
        for p in data.get("results", []):
            nh = ((p.get("neighborhood") or {}).get("name") or "").upper()
            if nh and (hood_upper in nh or nh in hood_upper):
                found.append(p)
        if not data.get("results"):
            break
        time.sleep(0.2)

    return found


def _get_street_candidates(parsed_req: dict, city_id: int) -> list:
    """
    Find candidate properties for a street-based requirement.
    Returns list of {id, address, status, city, neighborhood}.
    """
    if not city_id:
        return []

    street = parsed_req.get("street", "")
    if not street:
        return []

    search_term = _developer("_street_to_search_term")(street)
    print(f"[forsale] Searching street '{search_term}' in city {city_id}...")
    return _developer("_search_city_by_street")(city_id, search_term)


def _read_forsale_cache(cache_path: Path):
    """Cached answer, or None. An older bare list was a finished response."""
    if not cache_path.exists():
        return None
    age = time.time() - cache_path.stat().st_mtime
    if age >= FORSALE_CACHE_TTL:
        return None
    try:
        with open(cache_path) as f:
            cached = json.load(f)
    except Exception:
        return None
    if isinstance(cached, list):
        return {"listings": cached, "coverage": "complete", "note": None}
    if isinstance(cached, dict) and isinstance(cached.get("listings"), list):
        return {
            "listings": cached["listings"],
            "coverage": cached.get("coverage") or "complete",
            "note": cached.get("note"),
        }
    return None


def _write_forsale_cache(cache_path: Path, answer: dict) -> None:
    with open(cache_path, "w") as f:
        json.dump(
            {
                "listings": answer["listings"],
                "coverage": answer["coverage"],
                "note": answer["note"],
            },
            f,
        )


def _trim_listings(rows: list, user_prop_ids: set) -> list:
    owned = {str(prop_id) for prop_id in user_prop_ids}
    kept = [row for row in rows if str(row.get("id")) not in owned]
    kept.sort(key=lambda row: (row.get("price_upx") is None, row.get("price_upx") or 0))
    return kept[:20]


def _snapshot_answer(coll_entry: dict):
    """Local listings for this collection, or None when the snapshot cannot name them.

    None keeps the live scan. coverage "complete" is a finished crawl within
    36 hours, so an empty list means nothing matching is listed. coverage
    "partial" is whatever priced rows are already stored. An empty partial
    list is not proof the city was crawled.
    """
    scraper_dir = str(SCRIPT_DIR.parent / "scraper")
    if scraper_dir not in sys.path:
        sys.path.insert(0, scraper_dir)
    try:
        from listings_db import (
            DEFAULT_DB,
            connect,
            listings_for_requirement,
            partial_snapshot_note,
        )
    except Exception:
        return None
    if not DEFAULT_DB.exists():
        return None

    req_type = coll_entry.get("req_type", "")
    parsed = coll_entry.get("parsed_req") or {}
    city_id = coll_entry.get("city_id")
    if not city_id:
        return None
    neighborhood = None
    street = None
    if req_type in ("neighborhood_city", "neighborhood"):
        neighborhood = parsed.get("neighborhood")
        if not neighborhood:
            return None
    elif req_type in ("street_city", "street"):
        street = parsed.get("street")
        if not street:
            return None
    else:
        return None

    conn = connect(DEFAULT_DB)
    try:
        query = dict(city_id=int(city_id), neighborhood=neighborhood, street=street)
        fresh = listings_for_requirement(conn, **query)
        if fresh is not None:
            return {"coverage": "complete", "listings": fresh, "note": None}
        partial = listings_for_requirement(conn, require_fresh=False, **query)
        if partial is None:
            return None
        return {
            "coverage": "partial",
            "listings": partial,
            "note": partial_snapshot_note(conn),
        }
    except Exception:
        return None
    finally:
        conn.close()


def find_forsale_for_collection(coll_entry: dict, user_prop_ids: set) -> dict:
    """
    Find for-sale properties that would qualify for a collection.

    Returns {listings, coverage, note}. listings are sorted by UPX price
    ascending and are not pre-filtered by currency — the UI filters client-side.
    Each listing is {id, address, price_upx, price_usd, currency, markup_pct,
    mint_price, city, neighborhood, owner_username}.

    coverage is "complete" (finished local crawl), "partial" (stored rows only),
    "live" (a scan just ran), or "unsupported". note is set for a partial snapshot.
    """
    coll_id = coll_entry["id"]
    cache_path = FORSALE_CACHE_DIR / f"coll_{coll_id}.json"
    cached = _read_forsale_cache(cache_path)
    if cached is not None:
        return cached

    req_type = coll_entry.get("req_type", "")
    parsed_req = coll_entry.get("parsed_req", {})
    city_id = coll_entry.get("city_id")

    if req_type not in SUPPORTABLE_TYPES:
        return {"listings": [], "coverage": "unsupported", "note": None}

    # A snapshot that can name this requirement answers it, including a partial
    # one. Falling through here would call Upland and could cache a miss as if
    # the city had been searched.
    snapshot = _snapshot_answer(coll_entry)
    if snapshot is not None:
        answer = {
            "listings": _trim_listings(snapshot["listings"], user_prop_ids),
            "coverage": snapshot["coverage"],
            "note": snapshot["note"],
        }
        _write_forsale_cache(cache_path, answer)
        return answer

    # Get candidates
    if req_type in ("street_city", "street"):
        candidates = _get_street_candidates(parsed_req, city_id)
    else:
        candidates = _get_neighborhood_candidates(parsed_req, city_id)

    if not candidates:
        return {"listings": [], "coverage": "live", "note": None}

    # Filter: for sale only, not owned by user
    for_sale = [
        p for p in candidates
        if p.get("status") == "For sale"
        and str(p.get("id")) not in user_prop_ids
    ]

    if not for_sale:
        answer = {"listings": [], "coverage": "live", "note": None}
        _write_forsale_cache(cache_path, answer)
        return answer

    # Normalize shape and fetch prices
    normalized = []
    for p in for_sale[:20]:  # cap at 20 to limit API calls
        city_obj = p.get("city") or {}
        hood_obj = p.get("neighborhood") or {}
        normalized.append({
            "id": p.get("id") or p.get("prop_id"),
            "address": p.get("address") or p.get("full_address", ""),
            "city": city_obj.get("name", "") if isinstance(city_obj, dict) else str(city_obj),
            "neighborhood": hood_obj.get("name", "") if isinstance(hood_obj, dict) else str(hood_obj),
            "price_upx": None,
            "price_usd": None,
            "currency": "",
            "markup_pct": None,
            "owner_username": None,
            "mint_price": p.get("mintPrice"),
        })

    _fetch_prices_batch(normalized)

    # Default sort: UPX price ascending (unlisted/USD-only listings last).
    # Currency filtering and markup sorting are done client-side — all listings
    # are returned here so the UI can re-slice without re-fetching.
    result = sorted(normalized, key=lambda x: (x["price_upx"] is None, x["price_upx"] or 0))
    answer = {"listings": result, "coverage": "live", "note": None}
    _write_forsale_cache(cache_path, answer)
    return answer
