"""Choose which property sits in which collection.

A property can occupy one collection. The boost applies only when that
collection is full. City Pro can be completed for one city, and King of the
Street for one street. Those collections share a mutex so the search cannot
take both.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

from earnings.model import Collection, Holding

# Exact search stays on when the portfolio is this small. Larger portfolios
# keep the strongest collections and hill-climb. See PLAN.md.
EXACT_COLLECTION_LIMIT = 8
WINDOW_EXTRA = 6
NODE_LIMIT = 200_000
MUTEX_GROUP_LIMIT = 8
CURATED_LIMIT = 24


@dataclass(frozen=True)
class Solution:
    extra_annual: float
    assignment: dict[int, int]
    capped: bool = False


def solve(
    properties: list[Holding],
    collections: list[Collection],
    rate: float,
    focus_ids: frozenset[int] = frozenset(),
) -> Solution:
    weights = {prop.id: prop.unboosted_annual(rate) for prop in properties}
    chosen = _select_collections(properties, collections, weights, focus_ids)
    relevant = [
        prop
        for prop in properties
        if any(col.id in prop.collection_ids for col in chosen)
    ]
    if len(chosen) <= EXACT_COLLECTION_LIMIT:
        exact = _exact(relevant, chosen, weights)
        if not exact.capped:
            return exact
        climbed = _local_search(relevant, chosen, weights)
        if climbed.extra_annual > exact.extra_annual:
            return Solution(climbed.extra_annual, climbed.assignment, capped=True)
        return exact
    return _local_search(relevant, chosen, weights)


def _select_collections(
    properties: list[Holding],
    collections: list[Collection],
    weights: dict[int, float],
    focus_ids: frozenset[int],
) -> list[Collection]:
    completable: list[Collection] = []
    for collection in collections:
        if collection.slots < 1 or collection.boost <= 1:
            continue
        eligible = [
            prop for prop in properties if collection.id in prop.collection_ids
        ]
        if len(eligible) >= collection.slots:
            completable.append(collection)

    plain = [col for col in completable if not col.mutex]
    grouped: dict[str, list[Collection]] = {}
    for collection in completable:
        if collection.mutex:
            grouped.setdefault(collection.mutex, []).append(collection)

    kept: list[Collection] = []
    if len(plain) <= CURATED_LIMIT:
        kept.extend(plain)
    else:
        ranked = sorted(plain, key=lambda col: -_optimistic(col, properties, weights))
        must = [
            col
            for col in plain
            if any(
                col.id in prop.collection_ids and prop.id in focus_ids
                for prop in properties
            )
        ]
        picked = list(must)
        for collection in ranked:
            if collection in picked:
                continue
            picked.append(collection)
            if len(picked) >= CURATED_LIMIT:
                break
        kept.extend(picked)

    for members in grouped.values():
        ranked = sorted(members, key=lambda col: -_optimistic(col, properties, weights))
        must = [
            col
            for col in members
            if any(
                col.id in prop.collection_ids and prop.id in focus_ids
                for prop in properties
            )
        ]
        picked = list(must)
        for collection in ranked:
            if collection in picked:
                continue
            picked.append(collection)
            if len(picked) >= MUTEX_GROUP_LIMIT:
                break
        kept.extend(picked)
    kept.sort(key=lambda col: (-_optimistic(col, properties, weights), col.id))
    return kept


def _optimistic(
    collection: Collection,
    properties: list[Holding],
    weights: dict[int, float],
) -> float:
    eligible = sorted(
        (
            weights[prop.id]
            for prop in properties
            if collection.id in prop.collection_ids
        ),
        reverse=True,
    )
    if len(eligible) < collection.slots:
        return 0.0
    return (collection.boost - 1.0) * sum(eligible[: collection.slots])


def _exact(
    properties: list[Holding],
    collections: list[Collection],
    weights: dict[int, float],
) -> Solution:
    best = 0.0
    best_assignment: dict[int, int] = {}
    nodes = 0
    capped = False
    by_index = list(properties)

    def rec(
        index: int,
        used: list[bool],
        mutexes: set[str],
        score: float,
        assignment: dict[int, int],
    ) -> None:
        nonlocal best, best_assignment, nodes, capped
        nodes += 1
        if nodes > NODE_LIMIT:
            capped = True
            return
        if score > best + 1e-9:
            best = score
            best_assignment = dict(assignment)
        if index == len(collections) or capped:
            return
        bound = score + _bound(index, used, mutexes)
        if bound <= best + 1e-9:
            return
        rec(index + 1, used, mutexes, score, assignment)
        if capped:
            return
        collection = collections[index]
        if collection.mutex and collection.mutex in mutexes:
            return
        free = [
            i
            for i, prop in enumerate(by_index)
            if not used[i] and collection.id in prop.collection_ids
        ]
        free.sort(key=lambda i: -weights[by_index[i].id])
        window = free[: collection.slots + WINDOW_EXTRA]
        if len(window) < collection.slots:
            return
        if collection.mutex:
            mutexes.add(collection.mutex)
        for subset in combinations(window, collection.slots):
            if capped:
                break
            add = (collection.boost - 1.0) * sum(
                weights[by_index[i].id] for i in subset
            )
            for i in subset:
                used[i] = True
                assignment[by_index[i].id] = collection.id
            rec(index + 1, used, mutexes, score + add, assignment)
            for i in subset:
                used[i] = False
                del assignment[by_index[i].id]
        if collection.mutex:
            mutexes.remove(collection.mutex)

    def _bound(index: int, used: list[bool], mutexes: set[str]) -> float:
        remaining = [prop for i, prop in enumerate(by_index) if not used[i]]
        total = 0.0
        seen_mutex: dict[str, float] = {}
        for collection in collections[index:]:
            if collection.mutex and collection.mutex in mutexes:
                continue
            value = _optimistic(collection, remaining, weights)
            if collection.mutex:
                seen_mutex[collection.mutex] = max(
                    seen_mutex.get(collection.mutex, 0.0), value
                )
            else:
                total += value
        return total + sum(seen_mutex.values())

    rec(0, [False] * len(by_index), set(), 0.0, {})
    return Solution(best, best_assignment, capped)


def _local_search(
    properties: list[Holding],
    collections: list[Collection],
    weights: dict[int, float],
) -> Solution:
    seeds = [_greedy(properties, collections, weights)]
    for collection in collections:
        if collection.mutex:
            seeds.append(
                _greedy_after(properties, collections, weights, collection)
            )
    best_assignment = seeds[0]
    best = _score(best_assignment, collections, weights)
    for seed in seeds[1:]:
        score = _score(seed, collections, weights)
        if score > best + 1e-9:
            best = score
            best_assignment = seed
    assignment = best_assignment
    improved = True
    sweeps = 0
    while improved and sweeps < 4:
        improved = False
        sweeps += 1
        for left, right in combinations(collections, 2):
            if left.mutex != right.mutex and not _shares_a_property(
                left, right, properties
            ):
                continue
            trial = _reoptimize_pair(
                assignment, properties, collections, weights, left, right
            )
            score = _score(trial, collections, weights)
            if score > best + 1e-9:
                assignment = trial
                best = score
                improved = True
    return Solution(best, assignment, capped=False)


def _greedy_after(
    properties: list[Holding],
    collections: list[Collection],
    weights: dict[int, float],
    first: Collection,
) -> dict[int, int]:
    """Fill one collection, then run the normal greedy on what is left."""

    assignment: dict[int, int] = {}
    free = [
        prop for prop in properties if first.id in prop.collection_ids
    ]
    free.sort(key=lambda prop: (-weights[prop.id], prop.id))
    if len(free) >= first.slots:
        for prop in free[: first.slots]:
            assignment[prop.id] = first.id
    blocked = {first.mutex} if first.mutex else set()
    ordered = sorted(
        collections, key=lambda col: (-_optimistic(col, properties, weights), col.id)
    )
    for collection in ordered:
        if collection.id == first.id:
            continue
        if collection.mutex and collection.mutex in blocked:
            continue
        eligible = [
            prop
            for prop in properties
            if prop.id not in assignment and collection.id in prop.collection_ids
        ]
        if len(eligible) < collection.slots:
            continue
        eligible.sort(key=lambda prop: (-weights[prop.id], prop.id))
        for prop in eligible[: collection.slots]:
            assignment[prop.id] = collection.id
        if collection.mutex:
            blocked.add(collection.mutex)
    return assignment


def _shares_a_property(
    left: Collection, right: Collection, properties: list[Holding]
) -> bool:
    for prop in properties:
        if left.id in prop.collection_ids and right.id in prop.collection_ids:
            return True
    return False


def _greedy(
    properties: list[Holding],
    collections: list[Collection],
    weights: dict[int, float],
) -> dict[int, int]:
    assignment: dict[int, int] = {}
    mutexes: set[str] = set()
    ordered = sorted(
        collections, key=lambda col: (-_optimistic(col, properties, weights), col.id)
    )
    for collection in ordered:
        if collection.mutex and collection.mutex in mutexes:
            continue
        free = [
            prop
            for prop in properties
            if prop.id not in assignment and collection.id in prop.collection_ids
        ]
        if len(free) < collection.slots:
            continue
        free.sort(key=lambda prop: (-weights[prop.id], prop.id))
        for prop in free[: collection.slots]:
            assignment[prop.id] = collection.id
        if collection.mutex:
            mutexes.add(collection.mutex)
    return assignment


def _reoptimize_pair(
    assignment: dict[int, int],
    properties: list[Holding],
    collections: list[Collection],
    weights: dict[int, float],
    left: Collection,
    right: Collection,
) -> dict[int, int]:
    released = {
        prop_id
        for prop_id, collection_id in assignment.items()
        if collection_id in (left.id, right.id)
    }
    frozen = {
        prop_id: collection_id
        for prop_id, collection_id in assignment.items()
        if prop_id not in released
    }
    frozen_mutex = {
        col.mutex
        for col in collections
        if col.mutex and col.id in frozen.values() and col.id not in (left.id, right.id)
    }
    pool = [
        prop
        for prop in properties
        if prop.id not in frozen
        and (left.id in prop.collection_ids or right.id in prop.collection_ids)
    ]
    pair = [col for col in (left, right) if not col.mutex or col.mutex not in frozen_mutex]
    solved = _exact(pool, pair, weights)
    trial = dict(frozen)
    trial.update(solved.assignment)
    return trial


def _score(
    assignment: dict[int, int],
    collections: list[Collection],
    weights: dict[int, float],
) -> float:
    by_id = {col.id: col for col in collections}
    grouped: dict[int, list[int]] = {}
    for prop_id, collection_id in assignment.items():
        grouped.setdefault(collection_id, []).append(prop_id)
    total = 0.0
    mutexes: set[str] = set()
    for collection_id, members in grouped.items():
        collection = by_id.get(collection_id)
        if collection is None or len(members) != collection.slots:
            continue
        if collection.mutex and collection.mutex in mutexes:
            continue
        total += (collection.boost - 1.0) * sum(weights[prop_id] for prop_id in members)
        if collection.mutex:
            mutexes.add(collection.mutex)
    return total
