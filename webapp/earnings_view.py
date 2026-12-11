"""Rank mints and buys for the UplandScope earnings page."""

from __future__ import annotations

import base64
import json
import os
import sqlite3
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
SCRAPER = ROOT / "scraper"
for _path in (ROOT, SCRAPER):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from listings_db import street_search_term

from earnings.game_api import GameApi
from earnings.http_client import _trust_os_certificates
from earnings.optimize import Plan, recommend
from earnings.portfolio import (
    DEFAULT_RATE,
    Portfolio,
    apply_rules,
    load_account,
    load_file,
)
from earnings.portfolio import _listing_from_card
from earnings.report import _title, _upx

EXAMPLE = ROOT / "examples" / "portfolio.json"
LISTINGS_DB = ROOT / "data" / "listings.db"
MINT_CACHE = Path(__file__).resolve().parent / "cache" / "mint_prices.json"
LISTING_LIMIT = 20
STREET_SEARCHES = 6
SEARCH_PAGES = 2
DEVELOPERS_API = "https://api.prod.upland.me/developers-api/properties"
ESTIMATE_NOTE = (
    "Mint prices are estimated from the public yield. "
    "That yield follows the current owner, so a property you do not own "
    "can rank differently once it earns at your season rate."
)


def run_from_form(form) -> dict:
    """Build the results page from the earnings form."""

    mode = (form.get("mode") or "account").strip()
    budget = _parse_budget(form.get("budget"))
    rate = _parse_rate(form.get("annual_rate"))
    if mode == "sample":
        page = _present(load_file(EXAMPLE, budget=budget, rate=rate))
        page["source"] = "Sample portfolio"
        return page

    account = (form.get("eos_account") or "").strip()
    if not account:
        raise ValueError("Enter the appchain account name.")
    portfolio = load_account(
        account,
        budget=budget,
        rate=DEFAULT_RATE if rate is None else rate,
        candidate_ids=[],
        max_properties=_parse_limit(form.get("max_properties")),
    )
    extra: list[str] = []
    portfolio, listing_note = _attach_listings(portfolio)
    if listing_note:
        extra.append(listing_note)
    portfolio = _overlay_mints(portfolio)
    if extra:
        portfolio = replace(portfolio, notes=tuple(portfolio.notes) + tuple(extra))
    page = _present(portfolio)
    page["source"] = account
    return page


def listing_ids(
    db_path: Path,
    city_ids: list[int],
    budget: float,
    buyer_fee: float,
    skip: set[int],
    limit: int = LISTING_LIMIT,
    streets: list[str] | None = None,
) -> list[int]:
    """UPX listings in those cities that fit the budget.

    Listings on a street the account already owns come first. The rest are
    the cheapest asks.
    """

    if not city_ids or not db_path.exists():
        return []
    placeholders = ",".join("?" * len(city_ids))
    connection = sqlite3.connect(str(db_path), timeout=5)
    try:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(current_listings)")}
        address_sql = "address" if "address" in columns else "''"
        rows = connection.execute(
            f"""
            SELECT property_id, price, {address_sql}
            FROM current_listings
            WHERE currency = 'UPX' AND price > 0 AND city_id IN ({placeholders})
            ORDER BY price ASC
            """,
            city_ids,
        ).fetchall()
    finally:
        connection.close()

    needles = [street.upper() for street in (streets or []) if street]
    matched: list[int] = []
    rest: list[int] = []
    for property_id, price, address in rows:
        try:
            prop_id = int(property_id)
            ask = float(price)
        except (TypeError, ValueError):
            continue
        if prop_id in skip:
            continue
        if ask * (1.0 + buyer_fee) > budget + 1e-9:
            continue
        text = str(address or "").upper()
        bucket = matched if any(needle in text for needle in needles) else rest
        bucket.append(prop_id)
    picked = matched + rest
    return picked[:limit]


def streets_to_search(owned: list) -> list[tuple[int, str]]:
    """Streets the account owns the most of, as developers-API search terms."""

    counts: Counter[tuple[int, str]] = Counter()
    for prop in owned:
        if prop.city_id is None:
            continue
        term = street_search_term(prop.street_name)
        if not term:
            continue
        counts[(int(prop.city_id), term)] += 1
    return [key for key, _count in counts.most_common(STREET_SEARCHES)]


def for_sale_ids(streets: list[tuple[int, str]], search, skip: set[int], limit: int = 24) -> list[int]:
    """Property ids whose developers-API row says For sale."""

    found: list[int] = []
    seen = set(skip)
    for city_id, term in streets:
        for row in search(city_id, term) or []:
            if str(row.get("status") or "") != "For sale":
                continue
            try:
                prop_id = int(row.get("id"))
            except (TypeError, ValueError):
                continue
            if prop_id in seen:
                continue
            seen.add(prop_id)
            found.append(prop_id)
            if len(found) >= limit:
                return found
    return found


def developers_key_ready() -> bool:
    return bool(os.environ.get("UPLAND_APP_ID") and os.environ.get("UPLAND_SECRET"))


def _dev_search(city_id: int, term: str) -> list[dict]:
    _trust_os_certificates()
    if not developers_key_ready():
        return []
    token = base64.b64encode(
        f"{os.environ['UPLAND_APP_ID']}:{os.environ['UPLAND_SECRET']}".encode()
    ).decode()
    headers = {
        "Authorization": f"Basic {token}",
        "Accept": "application/json",
        "User-Agent": "UplandScope/earnings",
    }
    found: list[dict] = []
    for page in range(1, SEARCH_PAGES + 1):
        query = urlencode({
            "cityId": city_id,
            "currentPage": page,
            "pageSize": 100,
            "textSearch": term,
        })
        request = Request(f"{DEVELOPERS_API}?{query}", headers=headers)
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode())
        batch = payload.get("results") or []
        found.extend(batch)
        if len(batch) < 100:
            break
    return found


def _attach_listings(portfolio: Portfolio) -> tuple[Portfolio, str]:
    if not portfolio.owned:
        return portfolio, "No owned properties were loaded, so there is no street to search."
    skip = {prop.id for prop in portfolio.owned} | {item.id for item in portfolio.candidates}
    chosen: list[int] = []
    cities = sorted({prop.city_id for prop in portfolio.owned if prop.city_id is not None})
    needles = [street_search_term(prop.street_name) or "" for prop in portfolio.owned]
    if LISTINGS_DB.exists() and cities:
        chosen.extend(
            listing_ids(
                LISTINGS_DB,
                cities,
                portfolio.budget,
                portfolio.buyer_fee,
                skip,
                streets=[needle for needle in needles if needle],
            )
        )
    streets = streets_to_search(portfolio.owned)
    live_ids: list[int] = []
    live_error = False
    if streets and developers_key_ready():
        try:
            live_ids = for_sale_ids(streets, _dev_search, skip | set(chosen))
        except Exception:
            live_error = True
    elif streets and not developers_key_ready() and not chosen:
        return portfolio, (
            "Nothing for sale could be looked up. This server does not have the Upland developers key."
        )
    ordered: list[int] = []
    seen: set[int] = set()
    for prop_id in [*live_ids, *chosen]:
        if prop_id in seen:
            continue
        seen.add(prop_id)
        ordered.append(prop_id)
    chosen = ordered
    if not chosen:
        if live_error:
            return portfolio, "The street search failed, so nothing for sale was priced."
        return portfolio, "No listing on your streets fit this budget."

    game = GameApi()
    added = []
    for prop_id in chosen:
        if prop_id in skip:
            continue
        listing = _listing_from_card(game.property_card(prop_id), game.matches(prop_id))
        if listing is None:
            continue
        cost = listing.upx_cost(portfolio.buyer_fee)
        if cost is None or cost > portfolio.budget + 1e-9:
            continue
        added.append(listing)
        skip.add(prop_id)
        if len(added) >= LISTING_LIMIT:
            break
    if not added:
        return portfolio, "No UPX listing on your streets fit this budget."

    owned, candidates, collections = apply_rules(
        portfolio.owned,
        [*portfolio.candidates, *added],
        game.collections(),
    )
    portfolio = replace(
        portfolio,
        owned=owned,
        candidates=candidates,
        collections=collections,
    )
    note = f"Priced {len(added)} UPX listings on streets you already own."
    if live_error:
        note += " One street search failed, so some listings may be missing."
    return portfolio, note


def _overlay_mints(portfolio: Portfolio) -> Portfolio:
    props = [*portfolio.owned, *portfolio.candidates]
    known = _known_mints([prop.id for prop in props])
    if not known:
        return portfolio

    def paint(prop):
        mint = known.get(prop.id)
        if mint is None or mint <= 0:
            return prop
        return replace(prop, mint=float(mint), mint_estimated=False)

    return replace(
        portfolio,
        owned=[paint(prop) for prop in portfolio.owned],
        candidates=[paint(prop) for prop in portfolio.candidates],
    )


def _known_mints(prop_ids: list[int]) -> dict[int, float]:
    found: dict[int, float] = {}
    if MINT_CACHE.exists():
        try:
            cached = json.loads(MINT_CACHE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeError):
            cached = {}
        if isinstance(cached, dict):
            for prop_id in prop_ids:
                value = cached.get(str(prop_id))
                try:
                    mint = float(value)
                except (TypeError, ValueError):
                    continue
                if mint > 0:
                    found[prop_id] = mint

    missing = [prop_id for prop_id in prop_ids if prop_id not in found]
    if missing and LISTINGS_DB.exists():
        connection = sqlite3.connect(str(LISTINGS_DB), timeout=5)
        try:
            for start in range(0, len(missing), 900):
                chunk = missing[start : start + 900]
                placeholders = ",".join("?" * len(chunk))
                rows = connection.execute(
                    f"""
                    SELECT property_id, mint_price
                    FROM current_listings
                    WHERE property_id IN ({placeholders})
                    """,
                    [str(prop_id) for prop_id in chunk],
                ).fetchall()
                for property_id, mint_price in rows:
                    try:
                        mint = float(mint_price)
                        prop_id = int(property_id)
                    except (TypeError, ValueError):
                        continue
                    if mint > 0:
                        found[prop_id] = mint
        finally:
            connection.close()
    return found


def _present(portfolio: Portfolio) -> dict:
    plans = recommend(
        portfolio.owned,
        portfolio.candidates,
        portfolio.collections,
        portfolio.budget,
        portfolio.rate,
        portfolio.buyer_fee,
    )
    estimated_left = any(prop.mint is None for prop in [*portfolio.owned, *portfolio.candidates])
    notes = []
    for note in portfolio.notes:
        text = note.replace(
            "Pass --max-properties to read more.",
            "Raise the property limit to read more.",
        )
        if text == ESTIMATE_NOTE and not estimated_left:
            continue
        notes.append(text)

    upgrades = [plan for plan in plans if plan.kind == "upgrade"]
    finishes = [plan for plan in plans if plan.kind == "finish"]
    comparison = None
    if upgrades and finishes and upgrades[0].delta_annual > finishes[0].delta_annual:
        comparison = (
            "A full collection can still be the better buy. "
            f"Upgrading one adds {_upx(upgrades[0].delta_annual)} UPX a year. "
            f"Finishing a partial collection adds {_upx(finishes[0].delta_annual)} UPX a year."
        )
    return {
        "budget": _upx(portfolio.budget),
        "rate_pct": f"{portfolio.rate * 100:.2f}",
        "upx_on_chain": None if portfolio.upx_on_chain is None else _upx(portfolio.upx_on_chain),
        "owned_count": len(portfolio.owned),
        "candidate_count": len(portfolio.candidates),
        "notes": notes,
        "comparison": comparison,
        "plans": [_plan_view(plan, portfolio) for plan in plans],
        "empty_hint": "" if portfolio.candidates or notes else "No listing on your streets fit this budget.",
    }


def _plan_view(plan: Plan, portfolio: Portfolio) -> dict:
    return {
        "title": _title(plan),
        "kind": plan.kind,
        "cost": _upx(plan.cost),
        "annual_before": _upx(plan.annual_before),
        "annual_after": _upx(plan.annual_after),
        "delta": _upx(plan.delta_annual),
        "monthly": _upx(plan.delta_annual / 12),
        "payback": None if plan.payback_years is None else f"{plan.payback_years:.1f}",
        "one_time": _upx(plan.one_time) if plan.one_time > 0 else None,
        "left": _upx(portfolio.budget - plan.cost),
        "notes": list(plan.notes),
        "estimated": plan.estimated,
        "capped": plan.capped,
        "purchases": [
            {
                "label": item.label,
                "id": str(item.id),
                "source": "Mint" if item.source == "mint" else "Buy",
                "cost": _upx(item.upx_cost(portfolio.buyer_fee) or 0),
            }
            for item in plan.purchases
        ],
    }


def _parse_budget(raw: object) -> float | None:
    text = str(raw or "").strip().replace(",", "")
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        raise ValueError("Budget has to be a number of UPX.") from None
    if value <= 0:
        raise ValueError("Budget has to be greater than zero.")
    return value


def _parse_rate(raw: object) -> float | None:
    text = str(raw or "").strip().rstrip("%")
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        raise ValueError("Season rate has to be a percent, such as 14.70.") from None
    if value > 1:
        value = value / 100.0
    if value <= 0 or value > 0.5:
        raise ValueError("Season rate looks wrong. Use a percent such as 14.70.")
    return value


def _parse_limit(raw: object) -> int:
    text = str(raw or "").strip()
    if not text:
        return 100
    try:
        value = int(text)
    except ValueError:
        raise ValueError("Property limit has to be a whole number.") from None
    if value < 1 or value > 400:
        raise ValueError("Property limit has to be between 1 and 400.")
    return value


def _parse_ids(raw: object) -> list[int]:
    text = str(raw or "").replace(",", " ")
    ids: list[int] = []
    for token in text.split():
        if not token.isdigit():
            raise ValueError(f"{token} is not a property id.")
        ids.append(int(token))
    return ids
