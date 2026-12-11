import unittest

from earnings.assign import _local_search, solve
from earnings.model import Collection, Holding


def holding(prop_id: int, mint: float, collections: list[int]) -> Holding:
    return Holding(
        id=prop_id,
        mint=mint,
        address=f"p{prop_id}",
        collection_ids=frozenset(collections),
    )


class AssignTests(unittest.TestCase):
    def test_keeps_a_lower_mint_when_the_higher_one_earns_more_elsewhere(self):
        # Collection A pays 2x on one property. Collection B pays 1.9x and can
        # only use p1. Slotting p2 into A and p1 into B beats giving A the
        # higher mint and leaving B empty.
        collections = [
            Collection(1, "A", slots=1, boost=2.0),
            Collection(2, "B", slots=1, boost=1.9),
        ]
        props = [holding(1, 50, [1, 2]), holding(2, 40, [1])]
        solution = solve(props, collections, rate=1)
        self.assertAlmostEqual(solution.extra_annual, 85)
        self.assertEqual(solution.assignment[1], 2)
        self.assertEqual(solution.assignment[2], 1)

    def test_local_search_finds_the_same_split(self):
        collections = [
            Collection(1, "A", slots=1, boost=2.0),
            Collection(2, "B", slots=1, boost=1.9),
        ]
        props = [holding(1, 50, [1, 2]), holding(2, 40, [1])]
        weights = {prop.id: prop.mint for prop in props}
        solution = _local_search(props, collections, weights)
        self.assertAlmostEqual(solution.extra_annual, 85)

    def test_one_property_takes_the_higher_boost_only(self):
        collections = [
            Collection(1, "High", slots=1, boost=3),
            Collection(2, "Low", slots=1, boost=2),
        ]
        solution = solve([holding(1, 100, [1, 2])], collections, rate=1)
        self.assertEqual(solution.assignment, {1: 1})
        self.assertAlmostEqual(solution.extra_annual, 200)

    def test_city_pro_completes_one_city(self):
        collections = [
            Collection(100, "City A", slots=2, boost=1.4, mutex="citypro"),
            Collection(101, "City B", slots=2, boost=1.4, mutex="citypro"),
        ]
        props = [
            holding(1, 100, [100]),
            holding(2, 100, [100]),
            holding(3, 10, [101]),
            holding(4, 10, [101]),
        ]
        solution = solve(props, collections, rate=1)
        self.assertAlmostEqual(solution.extra_annual, 80)
        self.assertEqual(set(solution.assignment), {1, 2})

    def test_incomplete_collection_pays_no_boost(self):
        collections = [Collection(1, "Street", slots=3, boost=2)]
        props = [holding(1, 100, [1]), holding(2, 100, [1])]
        solution = solve(props, collections, rate=1)
        self.assertEqual(solution.assignment, {})
        self.assertEqual(solution.extra_annual, 0)


if __name__ == "__main__":
    unittest.main()
