"""Build a portfolio from a JSON file or from the chain plus the game API."""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path

from earnings.chain import ChainReader
from earnings.game_api import GameApi
from earnings.model import (
    CITY_PRO_ID,
    CITY_PRO_ID_SPACE,
    KING_OF_THE_STREET_ID,
    NEWBIE_ID,
    STREET_ID_SPACE,
    Collection,
    Holding,
    Listing,
    infer_base_annual,
)

DEFAULT_RATE = 0.147
DEFAULT_FEE = 0.05


@dataclass
class Portfolio:
    budget: float
    rate: float
    buyer_fee: float
    owned: list[Holding]
    candidates: list[Listing]
    collections: list[Collection]
    upx_on_chain: float | None = None
    truncated: bool = False
    notes: tuple[str, ...] = ()


def load_file(path: str | Path, *, budget: float | None = None, rate: float | None = None) -> Portfolio:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    collections = [_collection_from_json(row) for row in data.get("collections") or []]
    owned = [_holding_from_json(row) for row in data.get("owned") or []]
    candidates = [_listing_from_json(row) for row in data.get("candidates") or []]
    file_rate = float(data.get("annual_rate", DEFAULT_RATE))
    return Portfolio(
        budget=float(budget if budget is not None else data.get("upx", 0)),
        rate=float(rate if rate is not None else file_rate),
        buyer_fee=float(data.get("buyer_fee", DEFAULT_FEE)),
        owned=owned,
        candidates=candidates,
        collections=collections,
    )


def load_account(
    account: str,
    *,
    budget: float | None = None,
    rate: float = DEFAULT_RATE,
    buyer_fee: float = DEFAULT_FEE,
    candidate_ids: list[int] | None = None,
    max_properties: int = 100,
    chain: ChainReader | None = None,
    game: GameApi | None = None,
) -> Portfolio:
    chain = chain or ChainReader()
    game = game or GameApi()
    notes: list[str] = []
    balance = chain.upx_balance(account)
    rows, truncated = chain.owned_properties(account, limit=max_properties)
    if truncated:
        notes.append(
            f"Stopped after {len(rows)} properties. Pass --max-properties to read more. "
            "A collection that looks short may already be full."
        )
    catalog = game.collections()
    owned: list[Holding] = []
    for row in rows:
        card = game.property_card(row.id)
        matches = game.matches(row.id)
        owned.append(_holding_from_card(card, matches))
    candidates: list[Listing] = []
    owned_ids = {prop.id for prop in owned}
    for property_id in candidate_ids or []:
        if property_id in owned_ids:
            notes.append(f"Property {property_id} is already in the account.")
            continue
        card = game.property_card(property_id)
        matches = game.matches(property_id)
        listing = _listing_from_card(card, matches)
        if listing is None:
            status = card.get("status")
            currency = (card.get("on_market") or {}).get("currency")
            notes.append(
                f"Property {property_id} is {status} in {currency or 'n/a'}, so it is not an UPX mint or buy."
            )
            continue
        candidates.append(listing)
    owned, candidates, collections = apply_rules(owned, candidates, catalog)
    if any(prop.mint is None for prop in [*owned, *candidates]):
        notes.append(
            "Mint prices are estimated from the public yield. "
            "That yield follows the current owner, so a property you do not own "
            "can rank differently once it earns at your season rate."
        )
    return Portfolio(
        budget=float(balance if budget is None else budget),
        rate=rate,
        buyer_fee=buyer_fee,
        owned=owned,
        candidates=candidates,
        collections=collections,
        upx_on_chain=balance,
        truncated=truncated,
        notes=tuple(notes),
    )


def apply_rules(
    owned: list[Holding],
    candidates: list[Listing],
    catalog_rows: list[dict],
) -> tuple[list[Holding], list[Listing], list[Collection]]:
    """Add Newbie, City Pro, and King of the Street, then join match ids to the catalog.

    City Pro is one collection for a single city. King of the Street is one
    collection for a single street. A property is eligible for the city and
    the street it sits on.
    """

    catalog = {int(row["id"]): row for row in catalog_rows}
    collections: list[Collection] = []
    extra: dict[int, set[int]] = {}

    def grant(prop: Holding, collection_id: int) -> None:
        extra.setdefault(prop.id, set()).add(collection_id)

    newbie = catalog.get(NEWBIE_ID)
    if newbie is not None:
        collections.append(
            _collection_from_catalog(newbie, reward_claimed=len(owned) >= int(newbie["amount"]))
        )
        for prop in [*owned, *candidates]:
            grant(prop, NEWBIE_ID)

    city_template = catalog.get(CITY_PRO_ID)
    if city_template is not None:
        slots = int(city_template["amount"])
        owned_by_city: dict[int, int] = {}
        for prop in owned:
            if prop.city_id is not None:
                owned_by_city[prop.city_id] = owned_by_city.get(prop.city_id, 0) + 1
        claimed = any(count >= slots for count in owned_by_city.values())
        cities: dict[int, str] = {}
        for prop in [*owned, *candidates]:
            if prop.city_id is None:
                continue
            cities.setdefault(prop.city_id, prop.city_name or f"city {prop.city_id}")
        for city_id, city_name in sorted(cities.items()):
            virtual_id = CITY_PRO_ID_SPACE + city_id
            collections.append(
                _collection_from_catalog(
                    city_template,
                    collection_id=virtual_id,
                    name=f"City Pro — {city_name}",
                    reward_claimed=claimed,
                    mutex="citypro",
                )
            )
            for prop in [*owned, *candidates]:
                if prop.city_id == city_id:
                    grant(prop, virtual_id)

    street_template = catalog.get(KING_OF_THE_STREET_ID)
    if street_template is not None:
        slots = int(street_template["amount"])
        owned_by_street: dict[int, int] = {}
        for prop in owned:
            if prop.street_id is not None:
                owned_by_street[prop.street_id] = owned_by_street.get(prop.street_id, 0) + 1
        claimed = any(count >= slots for count in owned_by_street.values())
        streets: dict[int, str] = {}
        for prop in [*owned, *candidates]:
            if prop.street_id is None:
                continue
            streets.setdefault(prop.street_id, prop.street_name or f"street {prop.street_id}")
        for street_id, street_name in sorted(streets.items()):
            virtual_id = STREET_ID_SPACE + street_id
            collections.append(
                _collection_from_catalog(
                    street_template,
                    collection_id=virtual_id,
                    name=f"King of the Street — {street_name}",
                    reward_claimed=claimed,
                    mutex="street",
                )
            )
            for prop in [*owned, *candidates]:
                if prop.street_id == street_id:
                    grant(prop, virtual_id)

    rule_ids = {NEWBIE_ID, CITY_PRO_ID, KING_OF_THE_STREET_ID}
    used: set[int] = set()
    for prop in [*owned, *candidates]:
        used.update(prop.collection_ids)
    for collection_id in sorted(used):
        if collection_id in rule_ids or collection_id not in catalog:
            continue
        row = catalog[collection_id]
        owned_count = sum(1 for prop in owned if collection_id in prop.collection_ids)
        collections.append(
            _collection_from_catalog(
                row, reward_claimed=owned_count >= int(row["amount"])
            )
        )

    def with_extra(prop: Holding) -> Holding:
        added = extra.get(prop.id)
        if not added:
            return prop
        return replace(prop, collection_ids=prop.collection_ids | frozenset(added))

    return (
        [with_extra(prop) for prop in owned],
        [with_extra(prop) for prop in candidates],
        collections,
    )


def _collection_from_catalog(
    row: dict,
    *,
    collection_id: int | None = None,
    name: str | None = None,
    reward_claimed: bool = False,
    mutex: str | None = None,
) -> Collection:
    return Collection(
        id=int(row["id"] if collection_id is None else collection_id),
        name=name or str(row["name"]),
        slots=int(row["amount"]),
        boost=float(row["yield_boost"]),
        one_time_reward=float(row.get("one_time_reward") or 0),
        reward_claimed=reward_claimed,
        category=row.get("category"),
        mutex=mutex,
        requirements=str(row.get("requirements") or ""),
    )


def _holding_from_card(card: dict, matches: list[dict]) -> Holding:
    return Holding(
        id=int(card["prop_id"]),
        address=str(card.get("full_address") or ""),
        collection_ids=_match_ids(matches),
        base_annual=_base_from_card(card),
        mint_estimated=True,
        city_id=_nested_id(card.get("city")),
        street_id=_nested_id(card.get("street")),
        city_name=_nested_name(card.get("city")),
        street_name=_nested_name(card.get("street")),
    )


def _listing_from_card(card: dict, matches: list[dict]) -> Listing | None:
    status = str(card.get("status") or "")
    market = card.get("on_market") or {}
    currency = str(market.get("currency") or "UPX").upper()
    price = float(card.get("price") or 0)
    if status == "Unlocked":
        source = "mint"
        currency = "UPX"
    elif status == "For sale" and currency == "UPX":
        source = "sale"
    else:
        return None
    if price <= 0:
        return None
    holding = _holding_from_card(card, matches)
    return Listing(
        id=holding.id,
        address=holding.address,
        collection_ids=holding.collection_ids,
        base_annual=holding.base_annual,
        mint_estimated=True,
        city_id=holding.city_id,
        street_id=holding.street_id,
        city_name=holding.city_name,
        street_name=holding.street_name,
        price=price,
        source=source,
        currency=currency,
    )


def _base_from_card(card: dict) -> float:
    boost = float(card.get("collection_boost") or 1)
    return infer_base_annual(float(card.get("yield_per_hour") or 0), boost)


def _match_ids(matches: list[dict]) -> frozenset[int]:
    return frozenset(int(row["id"]) for row in matches if "id" in row)


def _nested_id(value: object) -> int | None:
    if isinstance(value, dict) and value.get("id") is not None:
        return int(value["id"])
    return None


def _nested_name(value: object) -> str:
    if isinstance(value, dict):
        return str(value.get("name") or "")
    return ""


def _collection_from_json(row: dict) -> Collection:
    return Collection(
        id=int(row["id"]),
        name=str(row["name"]),
        slots=int(row["slots"]),
        boost=float(row["boost"]),
        one_time_reward=float(row.get("one_time_reward") or 0),
        reward_claimed=bool(row.get("reward_claimed", False)),
        category=row.get("category"),
        mutex=row.get("mutex"),
        requirements=str(row.get("requirements") or ""),
    )


def _holding_from_json(row: dict) -> Holding:
    return Holding(
        id=int(row["id"]),
        address=str(row.get("address") or ""),
        collection_ids=frozenset(int(item) for item in row.get("collection_ids") or []),
        mint=_optional_float(row.get("mint")),
        base_annual=_optional_float(row.get("base_annual")),
        city_id=row.get("city_id"),
        street_id=row.get("street_id"),
        city_name=str(row.get("city_name") or ""),
        street_name=str(row.get("street_name") or ""),
        mint_estimated=bool(row.get("mint_estimated", False)),
    )


def _listing_from_json(row: dict) -> Listing:
    holding = _holding_from_json(row)
    return Listing(
        id=holding.id,
        address=holding.address,
        collection_ids=holding.collection_ids,
        mint=holding.mint,
        base_annual=holding.base_annual,
        city_id=holding.city_id,
        street_id=holding.street_id,
        city_name=holding.city_name,
        street_name=holding.street_name,
        mint_estimated=holding.mint_estimated,
        price=float(row["price"]),
        source=str(row.get("source") or "mint"),
        currency=str(row.get("currency") or "UPX"),
    )


def _optional_float(value: object) -> float | None:
    if value is None or value == "":
        return None
    return float(value)
