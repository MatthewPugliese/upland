import unittest

from earnings.chain import ChainReader, parse_asset, parse_property_row, upx_from_tokens
from earnings.model import CITY_PRO_ID, KING_OF_THE_STREET_ID, NEWBIE_ID, Holding, Listing
from earnings.portfolio import apply_rules


def row(owner: str, prop_id: int, upx: str = "0.00 UPX", fiat: str = "0.00 FIAT") -> dict:
    return {"a34": str(prop_id), "a35": owner, "f4": upx, "f3": fiat}


class ChainParseTests(unittest.TestCase):
    def test_parse_asset_and_upx_balance(self):
        amount, symbol = parse_asset("11055.00 UPX")
        self.assertEqual(amount, 11055)
        self.assertEqual(symbol, "UPX")
        balance = upx_from_tokens(
            [
                {"symbol": "SPARKLT", "contract": "sparklettkac", "amount": 30},
                {"symbol": "UPX", "contract": "upxtokenacct", "quantity": "800000.00 UPX"},
            ]
        )
        self.assertEqual(balance, 800_000)
        self.assertIsNone(upx_from_tokens([]))

    def test_property_row_asks(self):
        parsed = parse_property_row(row("alice", 42, "179961.00 UPX", "299.00 FIAT"))
        self.assertEqual(parsed.id, 42)
        self.assertEqual(parsed.owner, "alice")
        self.assertEqual(parsed.upx_ask, 179961)
        self.assertEqual(parsed.fiat_ask, 299)

    def test_owner_index_pages_and_stops_at_the_next_account(self):
        pages = {
            "alice": {
                "rows": [row("alice", 1), row("alice", 2)],
                "more": True,
                "next_key": "99",
            },
            "99": {
                "rows": [row("alice", 2), row("bob", 3)],
                "more": True,
                "next_key": "100",
            },
        }

        def poster(url, payload):
            self.assertIn("get_table_rows", url)
            return pages[payload["lower_bound"]]

        found, truncated = ChainReader(poster=poster).owned_properties("alice")
        self.assertEqual([item.id for item in found], [1, 2])
        self.assertFalse(truncated)

    def test_limit_reports_unread_properties(self):
        def poster(url, payload):
            return {
                "rows": [row("alice", 1), row("alice", 2)],
                "more": False,
            }

        found, truncated = ChainReader(poster=poster).owned_properties("alice", limit=1)
        self.assertEqual([item.id for item in found], [1])
        self.assertTrue(truncated)

    def test_upx_balance_request(self):
        def getter(url, cache=True):
            self.assertIn("account=alice", url)
            self.assertFalse(cache)
            return {"tokens": [{"symbol": "UPX", "contract": "upxtokenacct", "amount": 11055}]}

        self.assertEqual(ChainReader(getter=getter).upx_balance("ALICE"), 11055)

    def test_rejects_a_bad_account_name(self):
        with self.assertRaises(ValueError):
            ChainReader().upx_balance("not a name")


class RuleTests(unittest.TestCase):
    def test_rules_add_newbie_city_and_street(self):
        catalog = [
            {
                "id": NEWBIE_ID,
                "name": "Newbie",
                "amount": 1,
                "yield_boost": 1.1,
                "one_time_reward": 800,
                "category": 1,
                "requirements": "Own any 1 property in Upland",
            },
            {
                "id": CITY_PRO_ID,
                "name": "City Pro",
                "amount": 5,
                "yield_boost": 1.4,
                "one_time_reward": 1200,
                "category": 2,
                "requirements": "Own 5 properties in the same city",
            },
            {
                "id": KING_OF_THE_STREET_ID,
                "name": "King of the Street",
                "amount": 3,
                "yield_boost": 1.3,
                "one_time_reward": 950,
                "category": 1,
                "requirements": "Own 3 properties on the same street",
            },
            {
                "id": 50,
                "name": "Boca",
                "amount": 3,
                "yield_boost": 1.7,
                "one_time_reward": 1300,
                "category": 2,
                "requirements": "Own 3 properties in Boca",
            },
        ]
        owned = [
            Holding(
                id=1,
                address="1 Main",
                mint=10,
                collection_ids=frozenset([50]),
                city_id=51,
                street_id=9,
                city_name="Buenos Aires",
                street_name="ESPANA",
            )
        ]
        candidates = [
            Listing(
                id=2,
                address="2 Main",
                mint=20,
                collection_ids=frozenset(),
                city_id=51,
                street_id=9,
                city_name="Buenos Aires",
                street_name="ESPANA",
                price=20,
                source="mint",
            )
        ]
        owned, candidates, collections = apply_rules(owned, candidates, catalog)
        by_name = {col.name: col for col in collections}
        self.assertIn(NEWBIE_ID, owned[0].collection_ids)
        self.assertIn(NEWBIE_ID, candidates[0].collection_ids)
        self.assertTrue(by_name["Newbie"].reward_claimed)
        city = by_name["City Pro — Buenos Aires"]
        street = by_name["King of the Street — ESPANA"]
        self.assertIn(city.id, owned[0].collection_ids)
        self.assertIn(street.id, candidates[0].collection_ids)
        self.assertEqual(city.mutex, "citypro")
        self.assertEqual(street.mutex, "street")
        self.assertFalse(city.reward_claimed)
        self.assertFalse(street.reward_claimed)
        self.assertIn(50, owned[0].collection_ids)
        self.assertNotIn(50, candidates[0].collection_ids)
        self.assertFalse(by_name["Boca"].reward_claimed)


if __name__ == "__main__":
    unittest.main()
