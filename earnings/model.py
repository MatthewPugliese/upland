"""Portfolio objects the optimizer ranks."""

from __future__ import annotations

from dataclasses import dataclass

HOURS_PER_YEAR = 24 * 365

# Catalog category integers, in the same order the game uses for rarity.
CATEGORY_NAMES = {
    1: "Standard",
    2: "Limited",
    3: "Exclusive",
    4: "Rare",
    5: "Ultra Rare",
}

# These three collections are rules. Membership is not a fixed address list.
NEWBIE_ID = 7
CITY_PRO_ID = 21
KING_OF_THE_STREET_ID = 1
CITY_PRO_ID_SPACE = 10_000_000_000
STREET_ID_SPACE = 20_000_000_000


@dataclass(frozen=True)
class Collection:
    id: int
    name: str
    slots: int
    boost: float
    one_time_reward: float = 0.0
    reward_claimed: bool = False
    category: int | None = None
    # Collections that share a mutex can have only one of them completed.
    mutex: str | None = None
    requirements: str = ""

    @property
    def category_name(self) -> str:
        if self.category is None:
            return ""
        return CATEGORY_NAMES.get(self.category, "")


@dataclass(frozen=True)
class Holding:
    """A property the portfolio can slot into a collection.

    Set mint when you know the mint price. The season rate turns that into
    unboosted annual UPX. Set base_annual when the only figure available is
    the public yield, which already includes somebody's season rate.
    """

    id: int
    collection_ids: frozenset[int]
    address: str = ""
    mint: float | None = None
    base_annual: float | None = None
    city_id: int | None = None
    street_id: int | None = None
    city_name: str = ""
    street_name: str = ""
    mint_estimated: bool = False

    def unboosted_annual(self, rate: float) -> float:
        if self.mint is not None:
            return self.mint * rate
        if self.base_annual is not None:
            return self.base_annual
        raise ValueError(f"property {self.id} has no mint price and no base yield")

    @property
    def label(self) -> str:
        if self.address:
            return self.address
        return f"property {self.id}"


@dataclass(frozen=True)
class Listing(Holding):
    """A property that can be minted or bought with UPX."""

    price: float = 0.0
    source: str = "mint"  # "mint" or "sale"
    currency: str = "UPX"

    def upx_cost(self, buyer_fee: float) -> float | None:
        if self.currency.upper() != "UPX":
            return None
        if self.price <= 0:
            return None
        if self.source == "mint":
            return self.price
        if self.source == "sale":
            return self.price * (1.0 + buyer_fee)
        raise ValueError(f"unknown listing source {self.source!r} on {self.id}")


def infer_base_annual(yield_per_hour: float, collection_boost: float) -> float:
    """Turn the public per-hour yield into unboosted UPX per year.

    collection_boost on the property card is the boost already inside that
    yield. Dividing it out leaves the unboosted figure. The card does not say
    which season rate was used.
    """

    boost = collection_boost if collection_boost and collection_boost > 0 else 1.0
    return yield_per_hour * HOURS_PER_YEAR / boost
