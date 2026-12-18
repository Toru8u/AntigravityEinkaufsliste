import unittest

from categorizer import categorize_item, normalize_item_name
from quantity import increment_item_quantity


class QuantityTests(unittest.TestCase):
    def test_increment_plain_and_repeated_items(self):
        item = "Gurke 🥒"
        item = increment_item_quantity(item)
        self.assertEqual(item, "2x Gurke 🥒")
        item = increment_item_quantity(item)
        self.assertEqual(item, "3x Gurke 🥒")
        item = increment_item_quantity(item)
        self.assertEqual(item, "4x Gurke 🥒")

    def test_increment_existing_multiplier_variants(self):
        self.assertEqual(increment_item_quantity("1x Gurke"), "2x Gurke")
        self.assertEqual(increment_item_quantity("2 x Milch 🥛"), "3x Milch 🥛")
        self.assertEqual(increment_item_quantity("2× Brot 🍞"), "3x Brot 🍞")

    def test_increment_preserves_weight_or_pack_units(self):
        self.assertEqual(increment_item_quantity("500g Quark"), "2x 500g Quark")
        self.assertEqual(increment_item_quantity("2x 500g Quark"), "3x 500g Quark")
        self.assertEqual(increment_item_quantity("10 Eier 🥚"), "2x 10 Eier 🥚")
        self.assertEqual(increment_item_quantity("1 kg Kartoffeln 🥔"), "2x 1 kg Kartoffeln 🥔")

    def test_increment_legacy_leading_emoji_and_empty(self):
        self.assertEqual(increment_item_quantity("🥒 2x Gurke"), "🥒 3x Gurke")
        self.assertEqual(increment_item_quantity("   "), "")

    def test_incremented_items_normalize_and_categorize_cleanly(self):
        self.assertEqual(normalize_item_name("2x 500g Quark"), "quark")
        self.assertEqual(categorize_item("2x 500g Quark").id, "kuehl")
        self.assertEqual(normalize_item_name("2x 10 Eier 🥚"), "eier")
        self.assertEqual(categorize_item("2x 10 Eier 🥚").id, "kuehl")


if __name__ == "__main__":
    unittest.main()
