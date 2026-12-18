"""The edit history preserves valid round-trip blueprints."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_editor import BlueprintEditError, BlueprintHistory


def fixture():
    return {"blueprint": {"version": (2 << 48) | (1 << 32) | (23 << 16),
                          "entities": [
                              {"entity_number": 1, "name": "assembler",
                               "position": {"x": 1.5, "y": 1.5}},
                              {"entity_number": 2, "name": "inserter",
                               "position": {"x": 4.5, "y": 1.5}}]}}


class BlueprintEditorTests(unittest.TestCase):
    def test_move_rotate_delete_undo_redo(self):
        history = BlueprintHistory(fixture())
        history.move(1, 2, 0)
        self.assertEqual(history.current["blueprint"]["entities"][0]["position"]["x"], 3.5)
        history.rotate(2)
        self.assertEqual(history.current["blueprint"]["entities"][1]["direction"], 4)
        history.delete(2)
        self.assertEqual(len(history.current["blueprint"]["entities"]), 1)
        history.undo()
        self.assertEqual(len(history.current["blueprint"]["entities"]), 2)
        history.redo()
        self.assertEqual(len(history.current["blueprint"]["entities"]), 1)

    def test_bad_edits_refuse_without_mutating(self):
        history = BlueprintHistory(fixture())
        with self.assertRaises(BlueprintEditError):
            history.move(1, 0, 0)
        with self.assertRaises(BlueprintEditError):
            history.rotate(123)
        self.assertFalse(history.can_undo)

    def test_blueprint_book_is_not_flattened(self):
        with self.assertRaises(BlueprintEditError):
            BlueprintHistory({"blueprint_book": {"version": 0, "blueprints": []}})

    def test_wire_references_are_not_deleted(self):
        doc = fixture()
        doc["blueprint"]["entities"][0]["connections"] = {"1": {}}
        history = BlueprintHistory(doc)
        with self.assertRaises(BlueprintEditError):
            history.delete(2)
        self.assertEqual(len(history.current["blueprint"]["entities"]), 2)


if __name__ == "__main__":
    unittest.main()
