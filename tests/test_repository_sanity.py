"""Fast checks for the files that define the public AHF Control release."""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from ui.interface_language import TRANSLATIONS
from version import APP_VERSION


ROOT = Path(__file__).resolve().parents[1]


class RepositorySanityTests(unittest.TestCase):
    def test_installer_version_matches_application_version(self) -> None:
        installer = (ROOT / "installer" / "AHF-Silumin.iss").read_text(encoding="utf-8")
        match = re.search(r'(?m)^\s*#define AppVersion "([^"]+)"', installer)
        self.assertIsNotNone(match, "Installer must define AppVersion.")
        self.assertEqual(match.group(1), APP_VERSION)

    def test_register_map_is_valid_and_usable(self) -> None:
        register_map = json.loads(
            (ROOT / "registers" / "register_map.json").read_text(encoding="utf-8")
        )
        self.assertIsInstance(register_map, list)
        self.assertGreater(len(register_map), 0)
        required_fields = {
            "sheet", "category", "function", "address", "bytes",
            "data_type", "name", "unit", "range", "access", "note",
        }
        for index, record in enumerate(register_map):
            with self.subTest(record=index):
                self.assertTrue(required_fields.issubset(record))
                self.assertRegex(record["address"], r"^0x[0-9A-Fa-f]{4}$")
                self.assertIn(record["access"], {"R", "W", "RW", "R/W"})


    def test_localization_paint_filter_skips_item_models_and_custom_canvases(self) -> None:
        source = (ROOT / "ui" / "interface_language.py").read_text(encoding="utf-8")
        event_filter = source.split("    def eventFilter", 1)[1].split("    def change", 1)[0]
        paint_branch = event_filter.split("elif event_type == QEvent.Type.Paint", 1)[1]
        self.assertIn("(QLabel, QPushButton, QCheckBox, QGroupBox, QDialog)", paint_branch)
        self.assertNotIn("QTableWidget", paint_branch)
        self.assertNotIn("QTreeWidget", paint_branch)
        self.assertNotIn("QComboBox", paint_branch)
        self.assertNotIn("QAbstractItemView", paint_branch)
        self.assertNotIn("parentWidget()", paint_branch)

    def test_translation_model_data_is_written_only_when_changed(self) -> None:
        source = (ROOT / "ui" / "interface_language.py").read_text(encoding="utf-8")
        self.assertIn("if widget.itemData(index, 400) != original:", source)
        self.assertIn("if widget.itemData(index, 401) != target:", source)
        self.assertIn("if item.data(400) != original:", source)
        self.assertIn("if item.data(401) != target:", source)


    def test_measurements_waveform_canvas_uses_legacy_paint_path(self) -> None:
        source = (ROOT / "ui" / "waveform_widget.py").read_text(encoding="utf-8")
        canvas_start = source.index("class MultiSignalWaveformCanvas")
        paint_start = source.index("    def paintEvent", canvas_start)
        paint_end = source.index("\n    def ", paint_start + 5)
        paint_method = source[paint_start:paint_end]
        self.assertNotIn("_tr(", paint_method)
        self.assertIn("painter.drawPath(path)", paint_method)
        self.assertIn("SAMPLES_PER_PHASE", paint_method)

    def test_waveform_translation_helper_has_qapplication_import(self) -> None:
        source = (ROOT / "ui" / "waveform_widget.py").read_text(encoding="utf-8")
        imports = source.split("from PySide6.QtWidgets import", 1)[1].split(")", 1)[0]
        self.assertIn("QApplication", imports)
        self.assertIn("def _tr(text: str)", source)

    def test_english_sidebar_and_register_catalog_labels_exist(self) -> None:
        expected = {
            "▦    Состояние": "▦    Status",
            "◎    Фазор сети": "◎    Grid phasor",
            "◉    Измерения": "◉    Measurements",
            "∿    Гармоники": "∿    Harmonics",
            "▤    Параметры": "▤    Parameters",
            "⚙    Настройка фильтра": "⚙    Filter settings",
            "♧    Журнал событий": "♧    Event log",
            "⚠    Журнал аварий": "⚠    Fault log",
            "⌁    Подключение": "⌁    Connection",
            "КАТАЛОГ РЕГИСТРОВ ПО КАТЕГОРИЯМ": "REGISTER CATALOG BY CATEGORY",
        }
        for source, translated in expected.items():
            with self.subTest(source=source):
                self.assertEqual(TRANSLATIONS.get(source), translated)


if __name__ == "__main__":
    unittest.main()
