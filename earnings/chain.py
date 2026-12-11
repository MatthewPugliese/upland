"""Read UPX and owned property ids from the Upland appchain.

Property rows live in playuplandme table t2. The second index is the owner
account. Sale asks are the f4 (UPX) and f3 (USD) asset fields. Mint price and
collection membership are not in this table.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from earnings.http_client import get_json, post_json

CHAIN_API = "https://chain-api.upland.me"
HISTORY_API = "https://chain-history.upland.me"
UPX_CONTRACT = "upxtokenacct"
PROPERTY_CONTRACT = "playuplandme"
PROPERTY_TABLE = "t2"
ACCOUNT_NAME = re.compile(r"^[a-z1-5.]{1,12}$")


@dataclass(frozen=True)
class ChainProperty:
    id: int
    owner: str
    upx_ask: float
    fiat_ask: float


def parse_asset(value: str) -> tuple[float, str]:
    text = str(value).strip()
    amount, symbol = text.split()
    return float(amount), symbol


def upx_from_tokens(tokens: list[dict]) -> float | None:
    for token in tokens:
        if token.get("symbol") != "UPX":
            continue
        if token.get("contract") not in (None, UPX_CONTRACT):
            continue
        quantity = token.get("quantity")
        if quantity:
            amount, _symbol = parse_asset(quantity)
            return amount
        return float(token["amount"])
    return None


def parse_property_row(row: dict) -> ChainProperty:
    upx_ask, _upx = parse_asset(row["f4"])
    fiat_ask, _fiat = parse_asset(row["f3"])
    return ChainProperty(
        id=int(row["a34"]),
        owner=str(row["a35"]),
        upx_ask=upx_ask,
        fiat_ask=fiat_ask,
    )


class ChainReader:
    def __init__(self, getter=get_json, poster=post_json):
        self._get = getter
        self._post = poster

    def upx_balance(self, account: str) -> float:
        account = _check_account(account)
        payload = self._get(
            f"{HISTORY_API}/v2/state/get_tokens?account={account}&limit=20",
            cache=False,
        )
        balance = upx_from_tokens(payload.get("tokens") or [])
        if balance is None:
            raise LookupError(f"{account} has no UPX balance on {UPX_CONTRACT}")
        return balance

    def owned_properties(self, account: str, limit: int | None = None) -> tuple[list[ChainProperty], bool]:
        account = _check_account(account)
        found: list[ChainProperty] = []
        seen: set[int] = set()
        lower: str | None = account
        truncated = False
        while lower:
            payload = self._post(
                f"{CHAIN_API}/v1/chain/get_table_rows",
                {
                    "code": PROPERTY_CONTRACT,
                    "scope": PROPERTY_CONTRACT,
                    "table": PROPERTY_TABLE,
                    "json": True,
                    "limit": 100,
                    "index_position": 2,
                    "key_type": "name",
                    "lower_bound": lower,
                },
            )
            rows = payload.get("rows") or []
            if not rows:
                break
            stopped = False
            for row in rows:
                parsed = parse_property_row(row)
                if parsed.owner != account:
                    stopped = True
                    break
                if parsed.id in seen:
                    continue
                seen.add(parsed.id)
                found.append(parsed)
                if limit is not None and len(found) >= limit:
                    position = rows.index(row)
                    more_same_owner = any(
                        str(later["a35"]) == account for later in rows[position + 1 :]
                    )
                    more_pages = not rows[position + 1 :] and bool(payload.get("more"))
                    return found, more_same_owner or more_pages
            if stopped or not payload.get("more"):
                break
            lower = payload.get("next_key") or ""
        return found, truncated


def _check_account(account: str) -> str:
    name = account.strip().lower()
    if not ACCOUNT_NAME.match(name):
        raise ValueError(
            "An Upland account name is 1 to 12 characters: a-z, 1-5, and dots."
        )
    return name
