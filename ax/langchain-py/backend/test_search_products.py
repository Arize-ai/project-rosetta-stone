"""Regression tests for search-products returning empty results.

The agent passes natural category names ("Outdoor Toys", "Board Games",
"Arts & Crafts") but the catalog stores slugs ("outdoor", "board-games",
"arts-crafts"). Filters used to require an exact lowercase match, so the
search came back empty.
"""

import sys
import types
import unittest
from unittest.mock import patch

# Stub the chroma client so importing backend.tools needs no running server.
_chroma_stub = types.ModuleType("backend.chroma_client")
_chroma_stub.vector_search = lambda *a, **k: None
sys.modules.setdefault("backend.chroma_client", _chroma_stub)

from backend import tools  # noqa: E402


class ResolveCategoryTests(unittest.TestCase):
    def test_natural_names_resolve_to_catalog_slugs(self):
        cases = {
            "Outdoor Toys": "outdoor",
            "Board Games": "board-games",
            "Card Games": "card-games",
            "Arts & Crafts": "arts-crafts",
            "Building Toys": "building",
            "Pretend Play": "pretend-play",
            "Classic & Retro Toys": "classic & retro",
        }
        for given, expected in cases.items():
            self.assertEqual(tools._resolve_category(given), expected, given)

    def test_unknown_category_is_ignored(self):
        self.assertIsNone(tools._resolve_category("Nonexistent Widgets"))


class SearchProductsTests(unittest.TestCase):
    def _search(self, **kwargs):
        return tools.search_products.invoke(kwargs)

    def test_category_filter_without_vector_search(self):
        with patch.object(tools, "vector_search", return_value=None):
            res = self._search(category="Board Games")
        self.assertGreater(res["totalFound"], 0)
        self.assertTrue(all(r["category"] == "board-games" for r in res["results"]))

    def test_unknown_category_does_not_empty_results(self):
        with patch.object(tools, "vector_search", return_value=None):
            res = self._search(category="Nonexistent Widgets")
        self.assertGreater(res["totalFound"], 0)

    def test_filtered_vector_search_falls_back_to_unfiltered(self):
        pid = tools.products[0]["id"]
        calls = []

        def fake(query, n, where):
            calls.append(where)
            return [pid] if where is None else []

        with patch.object(tools, "vector_search", side_effect=fake):
            res = self._search(query="outdoor toys", category="Outdoor Toys", min_age=3)
        self.assertEqual(calls[0], {"$and": [{"category": {"$eq": "outdoor"}}, {"ageMax": {"$gte": 3}}]})
        self.assertIsNone(calls[1])
        self.assertEqual(res["totalFound"], 1)


if __name__ == "__main__":
    unittest.main()
