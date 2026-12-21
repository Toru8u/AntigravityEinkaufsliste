from types import SimpleNamespace
import unittest

import requests

from emoji_enricher import (
    _EMOJI_OVERRIDE_RULES,
    _PRODUCT_EMOJI_RULES,
    add_product_emoji,
    get_product_emoji,
    has_emoji,
    strip_emojis,
)
from main import reorder_tasks_in_todoist


class FakeSyncResponse:
    def __init__(self, status_code=200, json_data=None):
        self.status_code = status_code
        self._json_data = json_data if json_data is not None else {}

    def json(self):
        return self._json_data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)


class FakeSyncSession:
    def __init__(self, fail_command_type=None):
        self.calls = []
        self.fail_command_type = fail_command_type

    def post(self, url, headers=None, json=None, timeout=None):
        self.calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        commands = json.get("commands", [])
        sync_status = {}
        for cmd in commands:
            if self.fail_command_type and cmd["type"] == self.fail_command_type:
                sync_status[cmd["uuid"]] = {"error": "forced failure"}
            else:
                sync_status[cmd["uuid"]] = "ok"
        return FakeSyncResponse(200, {"sync_status": sync_status})


class EmojiEnricherTests(unittest.TestCase):
    def test_has_and_strip_emoji(self):
        self.assertTrue(has_emoji("🥦 Brokkoli"))
        self.assertTrue(has_emoji("Karotten 🥕"))
        self.assertFalse(has_emoji("Brokkoli"))
        self.assertEqual(strip_emojis("🥦 2x Brokkoli 🥕"), "2x Brokkoli")

    def test_adds_product_emojis_when_missing(self):
        self.assertEqual(add_product_emoji("Brokkoli"), "Brokkoli 🥦")
        self.assertEqual(add_product_emoji("Karotten"), "Karotten 🥕")
        self.assertEqual(add_product_emoji("Möhren"), "Möhren 🥕")
        self.assertEqual(add_product_emoji("2x Karotten"), "2x Karotten 🥕")
        self.assertEqual(add_product_emoji("500g Gurken"), "500g Gurken 🥒")
        self.assertEqual(add_product_emoji("Vollmilch"), "Vollmilch 🥛")
        self.assertEqual(add_product_emoji("Gouda Käse"), "Gouda Käse 🧀")
        self.assertEqual(add_product_emoji("Vollkornbrot"), "Vollkornbrot 🍞")

    def test_preserves_existing_emojis(self):
        self.assertEqual(add_product_emoji("🥦 Brokkoli"), "🥦 Brokkoli")
        self.assertEqual(add_product_emoji("Karotten 🥕"), "Karotten 🥕")
        self.assertEqual(add_product_emoji("⭐ Brokkoli"), "⭐ Brokkoli")

    def test_leaves_items_without_clear_emoji_unchanged(self):
        self.assertIsNone(get_product_emoji("Quark"))
        self.assertIsNone(get_product_emoji("Spültabs"))
        self.assertIsNone(get_product_emoji("Unbekanntes Produkt XYZ"))
        self.assertEqual(add_product_emoji("Quark"), "Quark")
        self.assertEqual(add_product_emoji("Spültabs"), "Spültabs")

    def test_compound_overrides_prevent_wrong_emojis(self):
        self.assertIsNone(get_product_emoji("Kartoffelchips"))
        self.assertIsNone(get_product_emoji("Knoblauchpulver"))
        self.assertIsNone(get_product_emoji("Zwieback"))
        self.assertEqual(get_product_emoji("Apfelsaft"), "🧃")
        self.assertEqual(get_product_emoji("Kokosmilch"), "🥥")
        self.assertEqual(get_product_emoji("Süßkartoffel"), "🍠")
        self.assertEqual(get_product_emoji("Weintrauben"), "🍇")
        self.assertEqual(get_product_emoji("Schweinefilet"), "🥩")
        self.assertEqual(get_product_emoji("Teelichter"), "🕯️")
        self.assertEqual(get_product_emoji("2x Fürst von Metternich"), "🥂")
        self.assertEqual(get_product_emoji("KitKat"), "🍫")
        self.assertEqual(get_product_emoji("Duplo"), "🍫")
        self.assertEqual(get_product_emoji("Kovertüre"), "🍫")
        self.assertEqual(get_product_emoji("Sonnenblumenkerne"), "🌻")
        self.assertEqual(get_product_emoji("Antipasti"), "🫒")

    def test_all_configured_emojis_match_has_emoji(self):
        for rule in (*_EMOJI_OVERRIDE_RULES, *_PRODUCT_EMOJI_RULES):
            if rule.emoji is not None:
                self.assertTrue(has_emoji(rule.emoji), f"{rule.emoji!r} not recognized by EMOJI_RE")


class TodoistSyncReorderTests(unittest.TestCase):
    def test_reorder_with_content_updates(self):
        tasks = [
            SimpleNamespace(id="1", content="Brokkoli"),
            SimpleNamespace(id="2", content="Karotten 🥕"),
        ]
        session = FakeSyncSession()

        ok = reorder_tasks_in_todoist(
            tasks,
            content_updates={"1": "Brokkoli 🥦"},
            session=session,
        )

        self.assertTrue(ok)
        self.assertEqual(len(session.calls), 1)
        commands = session.calls[0]["json"]["commands"]
        self.assertEqual([c["type"] for c in commands], ["item_update", "item_reorder"])
        self.assertEqual(commands[0]["args"], {"id": "1", "content": "Brokkoli 🥦"})
        self.assertEqual(
            commands[1]["args"],
            {"items": [{"id": "1", "child_order": 1}, {"id": "2", "child_order": 2}]},
        )

    def test_reorder_batches_more_than_100_commands(self):
        tasks = [SimpleNamespace(id=str(i), content=f"Artikel {i}") for i in range(1, 106)]
        content_updates = {str(i): f"🥦 Artikel {i}" for i in range(1, 106)}
        session = FakeSyncSession()

        reorder_tasks_in_todoist(tasks, content_updates=content_updates, session=session)

        self.assertEqual(len(session.calls), 2)
        self.assertEqual(len(session.calls[0]["json"]["commands"]), 100)
        self.assertEqual(len(session.calls[1]["json"]["commands"]), 6)

    def test_reorder_raises_on_failed_sync_status(self):
        tasks = [SimpleNamespace(id="1", content="Brokkoli")]
        session = FakeSyncSession(fail_command_type="item_update")

        with self.assertRaises(RuntimeError):
            reorder_tasks_in_todoist(
                tasks,
                content_updates={"1": "🥦 Brokkoli"},
                session=session,
            )


if __name__ == "__main__":
    unittest.main()
