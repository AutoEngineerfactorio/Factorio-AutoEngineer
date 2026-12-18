"""Qt Blueprint Studio can move, rotate and undo validated entities."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from blueprint_encoder import encode_document
from PySide6.QtWidgets import QApplication
from qt_blueprint_studio import BlueprintStudio


class BlueprintStudioEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_move_rotate_and_undo_keep_exchange_valid(self):
        widget = BlueprintStudio()
        try:
            document = {"blueprint": {
                "version": (2 << 48) | (1 << 32) | (23 << 16),
                "entities": [{"entity_number": 1, "name": "assembling-machine-2",
                              "position": {"x": 1.5, "y": 1.5}}]}}
            self.assertTrue(widget.load_exchange(encode_document(document)))
            assert widget.document is not None
            widget.entities.selectRow(0)
            self.assertTrue(widget.move_button.isEnabled())
            widget.move_x.setValue(2)
            widget.move_button.click()
            self.assertEqual(widget.document["blueprint"]["entities"][0]["position"]["x"], 3.5)
            widget.entities.selectRow(0)
            widget.rotate_button.click()
            self.assertEqual(widget.document["blueprint"]["entities"][0]["direction"], 4)
            widget.undo_button.click()
            self.assertEqual(widget.document["blueprint"]["entities"][0].get("direction", 0), 0)
            self.assertTrue(widget.export_text.startswith("0"))
        finally:
            widget.close()

    def test_blueprint_book_is_not_editable(self):
        widget = BlueprintStudio()
        try:
            book = {"blueprint_book": {
                "version": (2 << 48) | (1 << 32) | (23 << 16),
                "active_index": 0, "blueprints": []}}
            self.assertTrue(widget.load_exchange(encode_document(book)))
            self.assertFalse(widget.move_button.isEnabled())
            self.assertFalse(widget.undo_button.isEnabled())
        finally:
            widget.close()


if __name__ == "__main__":
    unittest.main()
