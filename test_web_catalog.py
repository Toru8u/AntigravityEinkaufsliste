import json
from pathlib import Path
import unittest

from web.export_catalog import build_catalog


class WebCatalogTests(unittest.TestCase):
    def test_web_catalog_json_matches_python_rules(self):
        catalog_path = Path(__file__).resolve().parent / "web" / "catalog.json"
        self.assertTrue(
            catalog_path.is_file(),
            "web/catalog.json fehlt; bitte 'python web/export_catalog.py' ausführen.",
        )
        loaded = json.loads(catalog_path.read_text(encoding="utf-8"))
        self.assertEqual(loaded, build_catalog())


if __name__ == "__main__":
    unittest.main()
