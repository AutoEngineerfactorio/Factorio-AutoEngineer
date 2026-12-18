"""Offline regression tests for Codex blueprint ingestion, provenance and dedupe."""
import base64
import json
import sqlite3
import unittest
import zlib

from training.sync_factorio_codex import (
    INDEX,
    SOURCE,
    decode_exchange,
    ranking,
    walk_blueprints,
)


class CodexSyncTests(unittest.TestCase):
    def test_bounded_exchange_and_books(self):
        book = {
            "blueprint_book": {
                "blueprints": [
                    {"index": 3, "blueprint": {
                        "label": "A", "entities": [
                            {"name": "iron-chest", "position": {"x": 0, "y": 0}}
                        ]
                    }},
                    {"index": 4, "blueprint_book": {"blueprints": [
                        {"index": 2, "blueprint": {
                            "label": "B", "entities": [
                                {"name": "transport-belt", "position": {"x": 1, "y": 1}}
                            ]
                        }}
                    ]}}
                ]
            }
        }
        encoded = "0" + base64.b64encode(zlib.compress(
            json.dumps(book).encode("utf-8")
        )).decode("ascii")
        self.assertEqual(decode_exchange(encoded), book)
        self.assertEqual(decode_exchange(encoded + "\n"), book)
        self.assertEqual(
            [(route, value["label"]) for route, value in walk_blueprints(book)],
            [((3,), "A"), ((4, 2), "B")]
        )
        with self.assertRaises(ValueError):
            decode_exchange("1not-a-blueprint")

    def test_discovery_and_import_are_source_traced(self):
        with (SOURCE / "discovered.jsonl").open(encoding="utf-8") as source:
            metadata = [json.loads(line) for line in source]
        self.assertEqual(len(metadata), 476)
        self.assertTrue(all(entry.get("is_public") for entry in metadata))
        self.assertGreater(ranking({"title": "Pyanodons rail yard"}),
                           ranking({"title": "Simple mall"}))
        links = list(SOURCE.glob("linked-*.json"))
        self.assertEqual(len(links), 476)
        observed = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in links
        ]
        self.assertEqual(sum(item["new_indexed"] for item in observed), 7858)
        self.assertEqual(sum(item["duplicate_or_existing"] for item in observed), 1366)
        for item in observed:
            self.assertFalse(item["training_allowed"])
            self.assertTrue(item["post"].startswith(
                "https://factoriocodex.com/blueprints/"
            ))

    def test_library_index_consistency_and_rights(self):
        with sqlite3.connect(INDEX / "catalog.sqlite") as connection:
            self.assertEqual(
                connection.execute("PRAGMA quick_check").fetchone()[0], "ok"
            )
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM blueprints").fetchone()[0],
                86617
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM blueprints WHERE source LIKE ?",
                    ("%/factorio-codex/%",)
                ).fetchone()[0], 7858
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM blueprints WHERE training_allowed=1"
                ).fetchone()[0], 0
            )
        self.assertEqual(
            json.loads((INDEX / "manifest.json").read_text(encoding="utf-8"))[
                "unique_blueprints"
            ], 86617
        )


if __name__ == "__main__":
    unittest.main()
