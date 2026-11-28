"""Smoke checks of the 10xx-13xx and Trailblazer character definitions ported from Fribbels: each one loads, runs at
E0 and E6 as the main character and as a teammate, and is used instead of the text fallback."""

from __future__ import annotations

import unittest

from test_parsers import load_assets

from bot.calc import api, registry

# game id -> the definition id the engine should pick
PORTED = {
    "1004": "1004b1", "1006": "1006b1",
    "1001": "1001", "1015": "1015", "1103": "1103", "1104": "1104", "1106": "1106", "1107": "1107", "1108": "1108", "1109": "1109", "1110": "1110", "1111": "1111",
    "1112": "1112", "1208": "1208", "1209": "1209", "1210": "1210", "1211": "1211", "1212": "1212b1", "1213": "1213",
    "1214": "1214", "1215": "1215", "1217": "1217b1", "1218": "1218", "1220": "1220", "1221": "1221", "1222": "1222",
    "1223": "1223", "1224": "1224", "1225": "1225",
    "1314": "1314", "1315": "1315", "1317": "1317", "1321": "1321",
    **{str(i): str(i) for i in range(8001, 8011)},
}


class PortedCharacters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()

    def test_registered(self):
        chars = registry.characters()
        for did in PORTED.values():
            self.assertIn(did, chars)

    def test_evaluate(self):
        for cid, did in PORTED.items():
            for e in (0, 6):
                with self.subTest(cid=cid, eidolon=e):
                    ev = api.evaluate(self.assets, {"character": {"id": cid, "eidolon": e}}, [])
                    self.assertEqual(ev.character.get("definition"), did)
                    self.assertFalse(ev.approximate)
                    ev = api.evaluate(self.assets, {"character": {"id": "1102"},
                                                    "teammates": [{"id": cid, "eidolon": e}]}, [])
                    self.assertGreater(ev.total, 0)


if __name__ == "__main__":
    unittest.main()
