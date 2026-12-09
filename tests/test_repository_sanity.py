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
