import unittest

from categorizer import (
    DEFAULT_CATEGORY_ORDER,
    categorize_item,
    normalize_category_order,
    sort_tasks,
)


class CategorizerTests(unittest.TestCase):
    def test_requested_categories_and_order(self):
        items = [
            "Vollkornbrot",
            "Hähnchenbrust",
            "Joghurt",
            "Gurke",
            "Salami",
            "Zwiebeln",
            "Quark",
            "Milch",
            "Käse",
            "Brötchen",
        ]
        sorted_items = sort_tasks(items, key=lambda x: x)
        categories = [categorize_item(item).id for item in sorted_items]

        # gemuese -> kuehl -> fleisch -> brot
        self.assertEqual(
            categories,
            [
                "gemuese",
                "gemuese",
                "kuehl",
                "kuehl",
                "kuehl",
                "kuehl",
                "fleisch",
                "fleisch",
                "brot",
                "brot",
            ],
        )
        # Gurke and Zwiebeln stay together at the top
        self.assertEqual(sorted_items[:2], ["Gurke", "Zwiebeln"])

    def test_quantities_are_ignored(self):
        self.assertEqual(categorize_item("2x Bio-Gurken").id, "gemuese")
        self.assertEqual(categorize_item("500g Magerquark").id, "kuehl")
        self.assertEqual(categorize_item("10 Eier").id, "kuehl")
        self.assertEqual(categorize_item("1 kg Kartoffeln").id, "gemuese")

    def test_compound_edge_cases(self):
        self.assertEqual(categorize_item("TK-Spinat").id, "tiefkuehl")
        self.assertEqual(categorize_item("Tiefkühlpizza").id, "tiefkuehl")
        self.assertEqual(categorize_item("Tomatenmark").id, "vorrat")
        self.assertEqual(categorize_item("Passierte Tomaten").id, "vorrat")
        self.assertEqual(categorize_item("Kokosmilch").id, "vorrat")
        self.assertEqual(categorize_item("Apfelsaft").id, "getraenke")
        self.assertEqual(categorize_item("Hafermilch").id, "getraenke")
        self.assertEqual(categorize_item("Kartoffelchips").id, "snacks")
        self.assertEqual(categorize_item("Zwieback").id, "vorrat")
        self.assertEqual(categorize_item("Backpapier").id, "haushalt")
        self.assertEqual(categorize_item("Teelichter").id, "haushalt")
        self.assertEqual(categorize_item("Schweinefilet").id, "fleisch")
        self.assertEqual(categorize_item("Weintrauben").id, "gemuese")
        self.assertEqual(categorize_item("Kräuterbutter").id, "kuehl")
        self.assertEqual(categorize_item("Knoblauchbaguette").id, "brot")
        self.assertEqual(categorize_item("Trockenhefe").id, "vorrat")
        self.assertEqual(categorize_item("Gewürzgurken").id, "vorrat")
        self.assertEqual(categorize_item("Reis").id, "vorrat")
        self.assertEqual(categorize_item("Speiseeis").id, "tiefkuehl")
        self.assertEqual(categorize_item("Käsekuchen").id, "brot")
        self.assertEqual(categorize_item("Unbekanntes Produkt XYZ").id, "sonstiges")

    def test_new_item_categorizations(self):
        self.assertEqual(categorize_item("2x Fürst von Metternich").id, "getraenke")
        self.assertEqual(categorize_item("KitKat").id, "snacks")
        self.assertEqual(categorize_item("Kit Kat").id, "snacks")
        self.assertEqual(categorize_item("Duplo").id, "snacks")
        self.assertEqual(categorize_item("Kovertüre").id, "vorrat")
        self.assertEqual(categorize_item("Kuvertüre").id, "vorrat")
        self.assertEqual(categorize_item("Schokoladenkuvertüre").id, "vorrat")
        self.assertEqual(categorize_item("Peperoni").id, "gemuese")
        self.assertEqual(categorize_item("Peperoni 🌶️").id, "gemuese")
        self.assertEqual(categorize_item("Sonnenblumenkerne").id, "snacks")
        self.assertEqual(categorize_item("Kürbiskerne").id, "vorrat")
        self.assertEqual(categorize_item("Antipasti").id, "vorrat")

    def test_normalize_category_order(self):
        self.assertEqual(normalize_category_order(None), list(DEFAULT_CATEGORY_ORDER))
        custom = normalize_category_order(["snacks", "snacks", "unknown", "gemuese"])
        self.assertEqual(custom[0], "snacks")
        self.assertEqual(custom[1], "gemuese")
        self.assertEqual(len(custom), len(DEFAULT_CATEGORY_ORDER))
        self.assertEqual(set(custom), set(DEFAULT_CATEGORY_ORDER))

    def test_sort_tasks_with_custom_category_order(self):
        items = ["Gurke", "Schokolade", "Milch", "Vollkornbrot"]
        custom_order = ["snacks", "brot", "kuehl", "gemuese"]
        sorted_items = sort_tasks(items, key=lambda x: x, category_order=custom_order)
        self.assertEqual(sorted_items, ["Schokolade", "Vollkornbrot", "Milch", "Gurke"])

    def test_emoji_prefixed_items_categorize_and_sort_alphabetically(self):
        items = ["Zwiebeln", "🥕 2x Karotten", "🥦 Brokkoli"]
        self.assertEqual(categorize_item("🥦 Brokkoli").id, "gemuese")
        self.assertEqual(categorize_item("🥕 2x Karotten").id, "gemuese")
        self.assertEqual(
            sort_tasks(items, key=lambda x: x),
            ["🥦 Brokkoli", "🥕 2x Karotten", "Zwiebeln"],
        )


if __name__ == "__main__":
    unittest.main()

