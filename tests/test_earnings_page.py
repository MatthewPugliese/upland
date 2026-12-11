"""The earnings page ranks the sample portfolio and reads the listings snapshot."""

import sqlite3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "webapp"))

import earnings_view  # noqa: E402


class SamplePageTests(unittest.TestCase):
    def test_sample_keeps_the_upgrade_and_the_finish(self):
        page = earnings_view.run_from_form({"mode": "sample"})
        self.assertEqual(page["source"], "Sample portfolio")
        self.assertEqual(page["plans"][0]["kind"], "mixed")
        self.assertIn("90,000", page["plans"][0]["delta"])
        kinds = {plan["kind"] for plan in page["plans"]}
        self.assertEqual(kinds, {"mixed", "upgrade", "finish"})
        self.assertIn("70,000", page["comparison"])
        self.assertIn("20,000", page["comparison"])
        upgrade = next(plan for plan in page["plans"] if plan["kind"] == "upgrade")
        self.assertTrue(any("already full" in note for note in upgrade["notes"]))

    def test_blank_account_is_rejected(self):
        with self.assertRaises(ValueError):
            earnings_view.run_from_form({"mode": "account", "eos_account": "  "})


class ListingPickTests(unittest.TestCase):
    def test_cheapest_upx_listings_in_owned_cities(self):
        path = ROOT / "tests" / "_listings_pick.db"
        connection = sqlite3.connect(path)
        connection.execute(
            """
            CREATE TABLE current_listings (
                property_id TEXT PRIMARY KEY,
                currency TEXT,
                price REAL,
                city_id INTEGER
            )
            """
        )
        connection.executemany(
            "INSERT INTO current_listings VALUES (?, ?, ?, ?)",
            [
                ("10", "UPX", 100, 1),
                ("11", "UPX", 1000, 1),
                ("12", "USD", 50, 1),
                ("13", "UPX", 80, 2),
                ("14", "UPX", 90, 1),
            ],
        )
        connection.commit()
        connection.close()
        self.addCleanup(path.unlink, missing_ok=True)

        picked = earnings_view.listing_ids(
            path,
            city_ids=[1],
            budget=105,
            buyer_fee=0.05,
            skip={14},
            limit=20,
        )
        self.assertEqual(picked, [10])

    def test_a_street_you_own_comes_before_a_cheaper_listing(self):
        path = ROOT / "tests" / "_listings_street.db"
        connection = sqlite3.connect(path)
        connection.execute(
            """
            CREATE TABLE current_listings (
                property_id TEXT PRIMARY KEY,
                currency TEXT,
                price REAL,
                city_id INTEGER,
                address TEXT
            )
            """
        )
        connection.executemany(
            "INSERT INTO current_listings VALUES (?, ?, ?, ?, ?)",
            [
                ("10", "UPX", 100, 1, "1 OAK ST"),
                ("15", "UPX", 40, 1, "9 OTHER RD"),
            ],
        )
        connection.commit()
        connection.close()
        self.addCleanup(path.unlink, missing_ok=True)
        picked = earnings_view.listing_ids(
            path,
            city_ids=[1],
            budget=200,
            buyer_fee=0.05,
            skip=set(),
            limit=1,
            streets=["OAK"],
        )
        self.assertEqual(picked, [10])

    def test_for_sale_ids_skip_owned_and_unsold(self):
        rows = {
            (32, "VENICE"): [
                {"id": 1, "status": "Owned"},
                {"id": 2, "status": "For sale"},
                {"id": "3", "status": "For sale"},
            ]
        }
        picked = earnings_view.for_sale_ids(
            [(32, "VENICE")],
            search=lambda city_id, term: rows[(city_id, term)],
            skip={3},
        )
        self.assertEqual(picked, [2])


class EarningsRouteTests(unittest.TestCase):
    def test_sample_form_renders_the_three_plans(self):
        import app as webapp

        client = webapp.app.test_client()
        home = client.get("/earnings")
        self.assertEqual(home.status_code, 200)
        self.assertIn(b"Run the sample portfolio", home.data)
        self.assertNotIn(b"Property ids", home.data)
        self.assertIn(b"streets you already own", home.data)
        result = client.post("/earnings/run", data={"mode": "sample"})
        self.assertEqual(result.status_code, 200)
        body = result.data.decode()
        self.assertIn("Finish and upgrade", body)
        self.assertIn("already full", body)
        self.assertIn("70,000", body)
        self.assertIn("20,000", body)
        self.assertIn("90,000", body)
