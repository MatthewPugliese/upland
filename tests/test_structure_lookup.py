"""Store drops score as themselves, and stay out of the lot fitter."""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "webapp"))
sys.path.insert(0, str(ROOT / "optimizer"))

import score_calculator  # noqa: E402
from structure_fitter import STRUCTURES, structures_that_fit  # noqa: E402

_PLAN = ROOT / "docs" / "PUBLIC_SITE_PLAN.md"
_CATALOG_CATEGORY = {
    "Essential": "essential",
    "Entertainment": "entertainment",
    "Public Service": "public",
}
_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}
_SECTION_DATE = re.compile(
    r"^(January|February|March|April|May|June|July|August|September|October|"
    r"November|December)\s+(\d{1,2}),\s+(20\d{2})",
    re.I,
)
# Published-SU drops the 2026-12-11 pass had skipped. The plan headings use
# the post's name, including a leading "The" when the post uses one.
_WINDOW_NAMES = {
    "The Crooked Cod",
    "Cobweb & Co Antiques",
    "The Tipsy Teapot Cafe",
    "The Grimwood Hotel",
    "Salem Shawarma Kiosk",
    "Black Cat Curiosities Shop",
    "Olde Wonder Toys",
    "Old Crow Farm Market",
    "Mother Cluckers Chicken",
    "Madame Moon's Fortune Telling",
    "Grimwood Apothecary",
    "The Happy Harvest Cider House",
    "The Hollow Grave Funeral Home",
    "More Than Three Bottles Condiment Kiosk",
    "Crooked Coffin Workshop",
    "Haunted Ghost Tour House",
    "Grim Hollow Tombstone Makers",
    "The Sugar Ring Donut Kiosk",
    "The Dusty Tome Bookshop",
    "The Patchwork Hearth Quilt Shop",
    "The Willowbrook Grist Mill",
    "Uppie Research Lab",
    "Uppie Research Center",
}


def _section_date(line: str):
    match = _SECTION_DATE.match(line.strip())
    if not match:
        return None
    return (int(match.group(3)), _MONTHS[match.group(1).lower()], int(match.group(2)))


def plan_structure_rows() -> list[dict]:
    """Rows from the official-structures tables in the public-site plan."""
    text = _PLAN.read_text(encoding="utf-8")
    start = text.index("## Official structures recorded")
    end = text.index("## News that changes a tool")
    rows = []
    headers = None
    section = None
    for line in text[start:end].splitlines():
        if not line.startswith("|"):
            headers = None
            found = _section_date(line)
            if found:
                section = found
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not cells or set(cells[0]) <= set("- "):
            continue
        if cells[0] == "Structure":
            headers = cells
            continue
        if headers:
            row = dict(zip(headers, cells))
            row["date"] = section
            rows.append(row)
    return rows


def _assert_scored_and_unfitted(test, row, offered):
    name = row["Structure"]
    info = score_calculator._lookup(name)
    test.assertEqual(info.get("su"), int(row["SU"].replace(",", "")), name)
    test.assertEqual(info.get("su_cat"), _CATALOG_CATEGORY[row["Category"]], name)
    test.assertNotIn(name, STRUCTURES, name)
    test.assertNotIn(name, offered, name)


class StructureLookupTests(unittest.TestCase):
    def test_every_plan_structure_is_scored_or_explicitly_unscored(self):
        rows = plan_structure_rows()
        self.assertGreaterEqual(len(rows), 30)
        offered = {row["name"] for row in structures_that_fit(800, 30, 30)}
        for row in rows:
            name = row["Structure"]
            for field in ("Category", "SU", "Spark hours", "Price"):
                self.assertTrue(row.get(field), name)
            self.assertNotIn(name, STRUCTURES, name)
            self.assertNotIn(name, offered, name)
            info = score_calculator._lookup(name)
            if row["SU"] == "not stated":
                self.assertEqual(info, {}, name)
                continue
            self.assertEqual(info.get("su"), int(row["SU"].replace(",", "")), name)
            self.assertEqual(info.get("su_cat"), _CATALOG_CATEGORY[row["Category"]], name)

    def test_sep30_through_nov10_and_later_stated_su_score_and_do_not_fit(self):
        rows = plan_structure_rows()
        offered = {row["name"] for row in structures_that_fit(800, 30, 30)}
        window = []
        later = []
        for row in rows:
            if row["SU"] == "not stated":
                continue
            when = row["date"]
            self.assertIsNotNone(when, row["Structure"])
            if (2026, 9, 30) <= when <= (2026, 11, 10):
                window.append(row)
            elif when >= (2026, 11, 11):
                later.append(row)
        found = {row["Structure"] for row in window}
        self.assertTrue(_WINDOW_NAMES <= found)
        self.assertGreaterEqual(len(later), 16)
        for row in window + later:
            _assert_scored_and_unfitted(self, row, offered)

    def test_gingerbread_bakery_is_not_the_bakery(self):
        info = score_calculator._lookup("Gingerbread Bakery")
        self.assertEqual(info["su"], 1)
        self.assertEqual(info["su_cat"], "essential")
        self.assertNotIn("Gingerbread Bakery", STRUCTURES)
        self.assertNotIn(
            "Gingerbread Bakery",
            [row["name"] for row in structures_that_fit(800, 30, 30)],
        )

    def test_numbered_factory_still_uses_the_base_model(self):
        info = score_calculator._lookup("Micro Factory I")
        self.assertEqual(info["min_up2"], STRUCTURES["Micro Factory"]["min_up2"])

    def test_december_alpine_drop_has_published_units(self):
        glass = score_calculator._lookup("Alpine Snowflake Glassworks")
        kiosk = score_calculator._lookup("European Cocoa Kiosk")
        self.assertEqual((glass["su"], glass["su_cat"]), (2, "essential"))
        self.assertEqual((kiosk["su"], kiosk["su_cat"]), (1, "entertainment"))

    def test_placed_store_building_counts_and_has_no_invented_spark_cost(self):
        from recommender import compute_lu_balance
        from spark_estimator import get_spark_cost
        from what_if import _is_home

        balance = compute_lu_balance({
            "1": [
                {"buildingName": "Regional Hospital"},
                {"buildingName": "Gingerbread Bakery"},
                {"buildingName": "Family Home"},
            ],
        })
        self.assertEqual(balance["total_su"], 113)
        self.assertEqual(balance["by_cat"]["public"], 112)
        self.assertEqual(balance["by_cat"]["essential"], 1)
        self.assertEqual(balance["total_lu"], 2)
        self.assertIsNone(get_spark_cost("Regional Hospital"))
        self.assertIsNone(get_spark_cost("Backyard Storage Shed"))
        self.assertIsNotNone(get_spark_cost("Bank Headquarters"))
        self.assertTrue(_is_home({"buildingName": "Family Home"}))
        self.assertFalse(_is_home({"buildingName": "Gingerbread Bakery"}))

    def test_trove_exchange_buildings_score_as_public_and_do_not_fit(self):
        mint = score_calculator._lookup("UPX Mint")
        self.assertEqual((mint["su"], mint["su_cat"]), (28, "public"))
        self.assertNotIn("UPX Mint", STRUCTURES)
        names = [row["name"] for row in structures_that_fit(800, 30, 30)]
        self.assertNotIn("UPX Mint", names)
        self.assertNotIn("Regional Hospital", names)


if __name__ == "__main__":
    unittest.main()
