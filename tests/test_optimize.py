import unittest
from pathlib import Path

from earnings.model import Collection, Holding, Listing
from earnings.optimize import recommend
from earnings.portfolio import load_file

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "portfolio.json"


class OptimizeTests(unittest.TestCase):
    def test_example_prefers_the_full_collection_when_that_earns_more(self):
        portfolio = load_file(EXAMPLE)
        plans = recommend(
            portfolio.owned,
            portfolio.candidates,
            portfolio.collections,
            portfolio.budget,
            portfolio.rate,
            portfolio.buyer_fee,
        )
        self.assertGreaterEqual(len(plans), 2)
        both = plans[0]
        self.assertEqual(both.kind, "mixed")
        self.assertEqual({item.id for item in both.purchases}, {4, 5})
        self.assertAlmostEqual(both.delta_annual, 90_000)
        self.assertAlmostEqual(both.one_time, 5_000)
        self.assertAlmostEqual(both.cost, 500_000)

        singles = [plan for plan in plans if len(plan.purchases) == 1]
        upgrade = next(plan for plan in singles if plan.purchases[0].id == 4)
        finish = next(plan for plan in singles if plan.purchases[0].id == 5)
        self.assertEqual(upgrade.kind, "upgrade")
        self.assertEqual(finish.kind, "finish")
        self.assertGreater(upgrade.delta_annual, finish.delta_annual)
        self.assertAlmostEqual(upgrade.delta_annual, 70_000)
        self.assertAlmostEqual(finish.delta_annual, 20_000)
        self.assertTrue(any("already full" in note for note in upgrade.notes))
        self.assertTrue(any(note.startswith("Finish") for note in finish.notes))

    def test_budget_that_cannot_cover_the_upgrade_finishes_the_partial(self):
        portfolio = load_file(EXAMPLE, budget=150_000)
        plans = recommend(
            portfolio.owned,
            portfolio.candidates,
            portfolio.collections,
            portfolio.budget,
            portfolio.rate,
            portfolio.buyer_fee,
        )
        self.assertEqual([plan.purchases[0].id for plan in plans], [5])
        self.assertEqual(plans[0].kind, "finish")

    def test_sale_fee_loses_to_the_same_mint(self):
        portfolio = load_file(EXAMPLE)
        sale = Listing(
            id=6,
            address="2 Pine listed",
            mint=100_000,
            collection_ids=frozenset([11]),
            price=100_000,
            source="sale",
        )
        plans = recommend(
            portfolio.owned,
            [*portfolio.candidates, sale],
            portfolio.collections,
            portfolio.budget,
            portfolio.rate,
            buyer_fee=0.05,
        )
        alone = [plan for plan in plans if [item.id for item in plan.purchases] == [6]]
        self.assertEqual(alone, [])
        finish = next(plan for plan in plans if [item.id for item in plan.purchases] == [5])
        self.assertAlmostEqual(finish.cost, 100_000)

    def test_usd_listing_is_outside_the_upx_budget(self):
        portfolio = load_file(EXAMPLE)
        usd = Listing(
            id=7,
            address="USD lot",
            mint=1_000_000,
            collection_ids=frozenset([10]),
            price=100,
            source="sale",
            currency="USD",
        )
        plans = recommend(
            portfolio.owned,
            [usd],
            portfolio.collections,
            portfolio.budget,
            portfolio.rate,
            portfolio.buyer_fee,
        )
        self.assertEqual(plans, [])

    def test_lower_mint_in_a_full_collection_earns_the_base_rate(self):
        owned = [
            Holding(1, frozenset([10]), "1 Oak", mint=100_000),
            Holding(2, frozenset([10]), "2 Oak", mint=100_000),
        ]
        cheap = Listing(
            8, frozenset([10]), "side lot", mint=10_000, price=10_000, source="mint"
        )
        plans = recommend(
            owned,
            [cheap],
            [Collection(10, "Oak Street", slots=2, boost=2, reward_claimed=True)],
            budget=50_000,
            rate=0.1,
            buyer_fee=0.05,
        )
        self.assertEqual(len(plans), 1)
        self.assertEqual(plans[0].kind, "base")
        self.assertAlmostEqual(plans[0].delta_annual, 1_000)


if __name__ == "__main__":
    unittest.main()
