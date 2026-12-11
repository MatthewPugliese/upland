"""Rank mints and buys by the annual UPX they add."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

from earnings.assign import Solution, solve
from earnings.model import Collection, Holding, Listing

MAX_SHORTFALL = 3
PAIR_POOL = 15
CHEAP_POOL = 8


@dataclass(frozen=True)
class Plan:
    purchases: tuple[Listing, ...]
    cost: float
    annual_before: float
    annual_after: float
    one_time: float
    kind: str
    notes: tuple[str, ...]
    estimated: bool
    capped: bool

    @property
    def delta_annual(self) -> float:
        return self.annual_after - self.annual_before

    @property
    def payback_years(self) -> float | None:
        if self.delta_annual <= 1e-9:
            return None
        return self.cost / self.delta_annual

    @property
    def roi(self) -> float | None:
        if self.cost <= 0:
            return None
        return self.delta_annual / self.cost


def recommend(
    owned: list[Holding],
    candidates: list[Listing],
    collections: list[Collection],
    budget: float,
    rate: float,
    buyer_fee: float,
) -> list[Plan]:
    """Return plans inside the budget, best annual increase first.

    A plan is kept when no other plan has at least as much annual UPX, at
    least as much one-time bonus, and a lower or equal cost, with one of
    those strictly better.
    """

    catalog = {col.id: col for col in collections}
    owned_ids = {prop.id for prop in owned}
    affordable: list[tuple[Listing, float]] = []
    for listing in candidates:
        if listing.id in owned_ids:
            continue
        cost = listing.upx_cost(buyer_fee)
        if cost is None or cost > budget + 1e-9:
            continue
        affordable.append((listing, cost))

    before = _picture(owned, collections, rate)
    groups: list[tuple[Listing, ...]] = []
    for listing, _cost in affordable:
        groups.append((listing,))
    groups.extend(_shortfall_bundles(owned, affordable, collections, budget))
    groups.extend(_pairs(owned, affordable, collections, rate, budget, before))

    plans: list[Plan] = []
    seen: set[frozenset[int]] = set()
    for group in groups:
        key = frozenset(item.id for item in group)
        if key in seen or not key:
            continue
        cost = sum(item.upx_cost(buyer_fee) or 0.0 for item in group)
        if cost > budget + 1e-9:
            continue
        seen.add(key)
        plan = _evaluate(owned, group, collections, catalog, rate, cost, before)
        if plan.delta_annual > 1e-6:
            plans.append(plan)
    kept = _pareto(plans)
    kept.sort(key=lambda plan: (-plan.delta_annual, plan.cost, -plan.one_time))
    return kept


def _picture(
    properties: list[Holding],
    collections: list[Collection],
    rate: float,
    focus_ids: frozenset[int] = frozenset(),
) -> tuple[float, Solution]:
    solution = solve(properties, collections, rate, focus_ids)
    base = sum(prop.unboosted_annual(rate) for prop in properties)
    return base + solution.extra_annual, solution


def _evaluate(
    owned: list[Holding],
    purchases: tuple[Listing, ...],
    collections: list[Collection],
    catalog: dict[int, Collection],
    rate: float,
    cost: float,
    before: tuple[float, Solution],
) -> Plan:
    focus = frozenset(item.id for item in purchases)
    before_annual, before_solution = before
    after_props: list[Holding] = [*owned, *purchases]
    after_annual, after_solution = _picture(after_props, collections, rate, focus)
    one_time = _new_rewards(before_solution, after_solution, catalog)
    notes = _notes(owned, purchases, before_solution, after_solution, catalog)
    kind = _kind(purchases, before_solution, after_solution, catalog)
    estimated = any(item.mint_estimated or item.mint is None for item in purchases)
    return Plan(
        purchases=purchases,
        cost=cost,
        annual_before=before_annual,
        annual_after=after_annual,
        one_time=one_time,
        kind=kind,
        notes=tuple(notes),
        estimated=estimated,
        capped=before_solution.capped or after_solution.capped,
    )


def _completed(solution: Solution, catalog: dict[int, Collection]) -> set[int]:
    counts: dict[int, int] = {}
    for collection_id in solution.assignment.values():
        counts[collection_id] = counts.get(collection_id, 0) + 1
    return {
        collection_id
        for collection_id, count in counts.items()
        if collection_id in catalog and count >= catalog[collection_id].slots
    }


def _new_rewards(
    before: Solution, after: Solution, catalog: dict[int, Collection]
) -> float:
    fresh = _completed(after, catalog) - _completed(before, catalog)
    return sum(
        catalog[collection_id].one_time_reward
        for collection_id in fresh
        if not catalog[collection_id].reward_claimed
    )


def _kind(
    purchases: tuple[Listing, ...],
    before: Solution,
    after: Solution,
    catalog: dict[int, Collection],
) -> str:
    tags: set[str] = set()
    for listing in purchases:
        dest = after.assignment.get(listing.id)
        if dest is None or dest not in catalog:
            tags.add("base")
            continue
        collection = catalog[dest]
        before_count = sum(1 for cid in before.assignment.values() if cid == dest)
        if before_count >= collection.slots:
            tags.add("upgrade")
        else:
            tags.add("finish")
    if tags == {"upgrade"}:
        return "upgrade"
    if tags == {"finish"}:
        return "finish"
    if "upgrade" in tags and "finish" in tags:
        return "mixed"
    if "finish" in tags:
        return "finish"
    if "upgrade" in tags:
        return "upgrade"
    return "base"


def _notes(
    owned: list[Holding],
    purchases: tuple[Listing, ...],
    before: Solution,
    after: Solution,
    catalog: dict[int, Collection],
) -> list[str]:
    props = {prop.id: prop for prop in [*owned, *purchases]}
    notes: list[str] = []
    seen: set[int] = set()
    for listing in purchases:
        dest = after.assignment.get(listing.id)
        if dest is None or dest not in catalog:
            notes.append(
                f"{listing.label} does not enter a completed collection, so it earns the base rate."
            )
            continue
        if dest in seen:
            continue
        seen.add(dest)
        collection = catalog[dest]
        before_members = {
            prop_id for prop_id, cid in before.assignment.items() if cid == dest
        }
        after_members = {
            prop_id for prop_id, cid in after.assignment.items() if cid == dest
        }
        bought_here = [item for item in purchases if item.id in after_members]
        bought_text = ", ".join(item.label for item in bought_here)
        if len(before_members) >= collection.slots:
            removed = before_members - after_members
            if removed:
                replaced = props[min(removed, key=lambda prop_id: props[prop_id].mint or 0)]
                notes.append(
                    f"Place {bought_text} into {collection.name} "
                    f"({collection.boost:g}x), which is already full, "
                    f"in place of {replaced.label}."
                )
            else:
                notes.append(
                    f"Place {bought_text} into {collection.name} ({collection.boost:g}x)."
                )
        else:
            notes.append(
                f"Finish {collection.name} ({collection.boost:g}x, "
                f"{collection.slots} properties). {bought_text} fills "
                f"{'a slot' if len(bought_here) == 1 else 'the open slots'}, "
                f"and the boost applies to every property in the set."
            )
    return notes


def _shortfall_bundles(
    owned: list[Holding],
    affordable: list[tuple[Listing, float]],
    collections: list[Collection],
    budget: float,
) -> list[tuple[Listing, ...]]:
    bundles: list[tuple[Listing, ...]] = []
    for collection in collections:
        have = sum(1 for prop in owned if collection.id in prop.collection_ids)
        need = collection.slots - have
        if need <= 0 or need > MAX_SHORTFALL:
            continue
        options = [listing for listing, _cost in affordable if collection.id in listing.collection_ids]
        if len(options) < need:
            continue
        by_cost = sorted(options, key=lambda item: item.upx_cost(0) or item.price)
        by_mint = sorted(options, key=lambda item: -(item.mint or 0))
        seeds = [tuple(by_cost[:need]), tuple(by_mint[:need])]
        pool = by_cost[:CHEAP_POOL]
        if len(pool) >= need:
            seeds.extend(combinations(pool, need))
        for seed in seeds:
            cost = sum(item.upx_cost(0) or 0 for item in seed)
            # Fee is applied by the caller. A seed that only fits before the
            # fee is dropped later. Keep the pre-fee check loose.
            if cost <= budget * 1.2:
                bundles.append(tuple(seed))
    return bundles


def _pairs(
    owned: list[Holding],
    affordable: list[tuple[Listing, float]],
    collections: list[Collection],
    rate: float,
    budget: float,
    before: tuple[float, Solution],
) -> list[tuple[Listing, ...]]:
    scored: list[tuple[float, Listing, float]] = []
    for listing, cost in affordable:
        _after, solution = _picture([*owned, listing], collections, rate, frozenset({listing.id}))
        delta = (_after) - before[0]
        scored.append((delta, listing, cost))
    scored.sort(key=lambda row: -row[0])
    pool = scored[:PAIR_POOL]
    pairs: list[tuple[Listing, ...]] = []
    for left, right in combinations(pool, 2):
        if left[2] + right[2] <= budget + 1e-9:
            pairs.append((left[1], right[1]))
    return pairs


def _pareto(plans: list[Plan]) -> list[Plan]:
    kept: list[Plan] = []
    for plan in plans:
        dominated = False
        for other in plans:
            if other is plan:
                continue
            if (
                other.delta_annual >= plan.delta_annual - 1e-9
                and other.one_time >= plan.one_time - 1e-9
                and other.cost <= plan.cost + 1e-9
                and (
                    other.delta_annual > plan.delta_annual + 1e-9
                    or other.one_time > plan.one_time + 1e-9
                    or other.cost < plan.cost - 1e-9
                )
            ):
                dominated = True
                break
        if not dominated:
            kept.append(plan)
    return kept
