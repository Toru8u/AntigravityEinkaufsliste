import unittest

from emoji_enricher import add_product_emoji
from quick_add import (
    DEFAULT_QUICK_ADD_ITEMS,
    QuickAddItem,
    build_custom_emoji_map,
    chip_label,
    format_item_for_list,
    get_autocomplete_suggestions,
    normalize_quick_add_items,
)


class QuickAddTests(unittest.TestCase):
    def test_default_quick_add_items_match_user_spec(self):
        by_name = {item.name: item for item in DEFAULT_QUICK_ADD_ITEMS}
        self.assertNotIn("Käse", by_name)
        for expected in (
            "Milch",
            "Eier",
            "Brot",
            "Butter",
            "Banane",
            "Tomaten",
            "Gurke",
            "Karotten",
            "Zwiebeln",
            "Knoblauch",
            "Scheibenkäse",
            "Streukäse",
            "Frischkäse",
            "Joghurt",
            "Quark",
            "Sprudel",
        ):
            self.assertIn(expected, by_name)

        self.assertTrue(by_name["Brot"].emoji_only)
        self.assertEqual(by_name["Brot"].emoji, "🍞")
        self.assertTrue(by_name["Zwiebeln"].emoji_only)
        self.assertTrue(by_name["Knoblauch"].emoji_only)
        self.assertTrue(by_name["Tomaten"].emoji_only)
        self.assertTrue(by_name["Banane"].emoji_only)
        self.assertFalse(by_name["Scheibenkäse"].emoji_only)
        self.assertFalse(by_name["Streukäse"].emoji_only)
        self.assertFalse(by_name["Frischkäse"].emoji_only)
        self.assertFalse(by_name["Sprudel"].emoji_only)

    def test_chip_label_and_format_item_for_list(self):
        milch = QuickAddItem("Milch", "🥛", emoji_only=True)
        brot = QuickAddItem("Brot", "🍞", emoji_only=True)
        scheibenkaese = QuickAddItem("Scheibenkäse", "🧀", emoji_only=False)
        joghurt = QuickAddItem("Joghurt", "", emoji_only=False)
        joghurt_custom = QuickAddItem("Joghurt", "🥣", emoji_only=False)
        unknown_emoji_only = QuickAddItem("Unbekannt", "", emoji_only=True)

        self.assertEqual(chip_label(milch), "🥛")
        self.assertEqual(format_item_for_list(milch), "Milch 🥛")
        self.assertEqual(chip_label(brot), "🍞")
        self.assertEqual(format_item_for_list(brot), "Brot 🍞")
        self.assertEqual(chip_label(scheibenkaese), "Scheibenkäse")
        self.assertEqual(format_item_for_list(scheibenkaese), "Scheibenkäse 🧀")
        self.assertEqual(chip_label(joghurt), "Joghurt")
        self.assertEqual(format_item_for_list(joghurt), "Joghurt")
        self.assertEqual(chip_label(joghurt_custom), "Joghurt")
        self.assertEqual(format_item_for_list(joghurt_custom), "Joghurt 🥣")
        self.assertEqual(chip_label(unknown_emoji_only), "Unbekannt")

    def test_custom_emoji_map_integrates_with_enricher(self):
        items = [
            QuickAddItem("Joghurt", "🥣", emoji_only=False),
            QuickAddItem("Milch", "🥛", emoji_only=True),
            QuickAddItem("Gurke", "🥗", emoji_only=True),
        ]
        custom_map = build_custom_emoji_map(items)

        self.assertEqual(add_product_emoji("Joghurt", custom_emojis=custom_map), "Joghurt 🥣")
        self.assertEqual(
            add_product_emoji("500g Naturjoghurt", custom_emojis=custom_map),
            "500g Naturjoghurt 🥣",
        )
        # Custom emoji overrides built-in rule for Gurke
        self.assertEqual(add_product_emoji("Gurke", custom_emojis=custom_map), "Gurke 🥗")

    def test_normalize_quick_add_items(self):
        self.assertEqual(normalize_quick_add_items(None), list(DEFAULT_QUICK_ADD_ITEMS))
        self.assertEqual(normalize_quick_add_items([]), [])

        parsed = normalize_quick_add_items(
            [
                {"name": "Joghurt", "emoji": "🥣", "emoji_only": False},
                {"name": "2x Joghurt", "emoji": "🥛", "emoji_only": True},
                {"name": ""},
                "invalid",
                {"name": "Quark", "emoji": "", "emoji_only": False},
            ]
        )
        self.assertEqual(
            parsed,
            [
                QuickAddItem("Joghurt", "🥣", emoji_only=False),
                QuickAddItem("Quark", "", emoji_only=False),
            ],
        )

    def test_autocomplete_suggestions_ranking_and_custom_emojis(self):
        items = [
            QuickAddItem("Joghurt", "🥣", emoji_only=False),
            QuickAddItem("Karotten", "🥕", emoji_only=True),
        ]
        custom_map = build_custom_emoji_map(items)

        self.assertEqual(get_autocomplete_suggestions("   ", items), [])

        kar_suggestions = get_autocomplete_suggestions(
            "kar",
            items,
            existing_task_contents=["Karotten 🥕"],
            custom_emojis=custom_map,
            limit=6,
        )
        self.assertIn("Kartoffeln 🥔", kar_suggestions)
        self.assertIn("Karotten 🥕", kar_suggestions)
        # Not yet on list should rank before already on list
        self.assertLess(
            kar_suggestions.index("Kartoffeln 🥔"),
            kar_suggestions.index("Karotten 🥕"),
        )

        jog_suggestions = get_autocomplete_suggestions(
            "jog",
            items,
            custom_emojis=custom_map,
            limit=4,
        )
        self.assertEqual(jog_suggestions, ["Joghurt 🥣"])

        limited = get_autocomplete_suggestions("a", items, limit=3)
        self.assertEqual(len(limited), 3)


if __name__ == "__main__":
    unittest.main()
