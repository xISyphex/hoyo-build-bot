"""HoYoLAB and Enka showcase gear in the damage engine's relic format (bot/web/convert.py), from fixture data."""

from __future__ import annotations

import copy
import unittest

import genshin

from bot import optimize
from bot.calc.relics import main_value
from bot.games import starrail
from bot.hoyolab import starrail_build
from bot.models import Gear, Stat
from bot.web import convert
from tests.test_hoyolab import SR_INFO, _sr_info, _starrail
from tests.test_parsers import fixture, load_assets


def _hoyolab_response() -> dict:
    """The HoYoLAB fixture of test_hoyolab with stats a real piece can have: Head (HP), Hands (ATK), Sphere (Ice DMG)."""
    data = copy.deepcopy(_starrail(True))
    data["property_info"] = {**SR_INFO, "2": _sr_info(2, "ATK"), "29": _sr_info(29, "ATK"),
                             "60": _sr_info(60, "Ice DMG Boost", "Ice DMG Boost"), "58": _sr_info(58, "Break Effect")}
    char = data["avatar_list"][0]
    head, hands = char["relics"]
    head["properties"] = [{"property_type": 5, "value": "6.4%", "times": 2}, {"property_type": 7, "value": "4.6", "times": 2},
                          {"property_type": 29, "value": "3.8%", "times": 1}]
    hands["main_property"] = {"property_type": 2, "value": "352", "times": 0}
    hands["properties"] = [{"property_type": 6, "value": "12.9%", "times": 2}, {"property_type": 1, "value": "42", "times": 1}]
    sphere = char["ornaments"][0]
    sphere["main_property"] = {"property_type": 60, "value": "38.8%", "times": 0}
    sphere["properties"] = [{"property_type": 58, "value": "6.4%", "times": 1}]
    return data


class ConvertTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()
        cls.meta = cls.assets.data["hsr_meta"]
        cls.id_of = staticmethod(optimize._id_of(optimize.set_ids(cls.assets)))

    def sub_table(self, key: str) -> tuple[float, float]:
        from bot.calc.relics import PROP_OF
        entry = next(e for e in self.meta["relic"]["subAffix"]["5"].values() if e["Property"] == PROP_OF[key])
        return float(entry["BaseValue"]), float(entry["StepValue"])

    def test_hoyolab_gear(self):
        response = genshin.models.StarRailDetailCharacterResponse(**_hoyolab_response())
        build = starrail_build(self.assets, response.avatar_list[0])
        relics = [convert.gear_relic(self.assets, g, f"r{i}", build.character_id, self.id_of(g.set_name))
                  for i, g in enumerate(build.gear)]
        head, hands, sphere = relics
        self.assertEqual((head.slot, head.set_id, head.main, head.location), ("Head", "104", "hp", "1212"))
        self.assertAlmostEqual(head.main_value, main_value(self.meta, 5, "Head", "hp", 15))
        # substats rebuilt from the roll count: Speed keeps its hidden decimals (2 rolls shown as 4.6 -> 4.6 exact,
        # CRIT Rate 6.4% -> 2 rolls with 4 steps = 6.48%)
        base, step = self.sub_table("cr")
        self.assertAlmostEqual(head.subs["cr"], 2 * base + 4 * step)
        base, step = self.sub_table("spd")
        self.assertAlmostEqual(head.subs["spd"], min((2 * base + s * step for s in range(5)), key=lambda v: abs(v - 4.6)))
        self.assertAlmostEqual(head.subs["atk%"], 0.03888)
        self.assertEqual((hands.main, set(hands.subs)), ("atk", {"cd", "hp"}))
        self.assertEqual((sphere.main, sphere.set_id), ("dmg_ice", "304"))
        self.assertAlmostEqual(sphere.main_value, main_value(self.meta, 5, "Planar Sphere", "dmg_ice", 15))
        self.assertAlmostEqual(sphere.subs["be"], 0.0648, places=4)

    def test_hidden_hoyolab_gear_is_skipped(self):
        response = genshin.models.StarRailSimpleCharacterResponse(**_starrail(False))
        build = starrail_build(self.assets, response.avatar_list[0])
        self.assertEqual([convert.gear_relic(self.assets, g, "r", "1212", self.id_of(g.set_name)) for g in build.gear],
                         [None, None, None])

    def test_enka_showcase(self):
        profile = starrail.parse_profile(self.assets, "800000000", fixture("hsr_live.json"))
        build = profile.characters[0]
        raw = convert.raw_relics_by_slot(build, self.assets)
        self.assertEqual(set(raw), set(starrail.SLOT_ORDER))
        for gear in build.gear:
            exact = convert.gear_relic(self.assets, gear, "r", build.character_id, self.id_of(gear.set_name), raw[gear.slot])
            rebuilt = convert.gear_relic(self.assets, gear, "r", build.character_id, self.id_of(gear.set_name))
            props = raw[gear.slot]["_flat"]["props"]
            with self.subTest(slot=gear.slot):
                self.assertAlmostEqual(exact.main_value, props[0]["value"], places=6)
                self.assertEqual(sum(exact.subs.values()), sum(p["value"] for p in props[1:]))
                # the roll-count rebuild of the shown values lands on the same exact numbers
                self.assertEqual(set(rebuilt.subs), set(exact.subs))
                for key, value in exact.subs.items():
                    self.assertAlmostEqual(rebuilt.subs[key], value, places=6)

    def test_session_relics(self):
        profile = starrail.parse_profile(self.assets, "800000000", fixture("hsr_live.json"))
        builds = profile.characters
        ids = {id(g): f"r{n}" for n, g in enumerate(g for b in builds for g in b.gear)}
        relics = convert.session_relics(self.assets, builds, ids, self.id_of)
        self.assertEqual(len(relics), sum(len(b.gear) for b in builds))
        self.assertEqual(len({r.uid for r in relics}), len(relics))
        self.assertEqual({r.location for r in relics}, {b.character_id for b in builds})
        for r in relics:
            r.validate()

    def test_stat_names(self):
        self.assertEqual(convert.stat_key(Stat("HP", "6.9%")), "hp%")
        self.assertEqual(convert.stat_key(Stat("HP", "705"), "Head"), "hp")
        self.assertEqual(convert.stat_key(Stat("Ice DMG", "38.8%"), "Planar Sphere"), "dmg_ice")
        self.assertIsNone(convert.stat_key(Stat("Nonsense", "1")))
        # a piece with a main stat its slot can't have is skipped
        bad = Gear(slot="Head", set_name="Hunter of Glacial Forest", level=15, rarity=5, main=Stat("CRIT Rate", "32.4%"),
                   subs=[Stat("SPD", "2", 1)])
        self.assertIsNone(convert.gear_relic(self.assets, bad, "r", "1212", "104"))
        # a showcase entry of another piece (different substats) is not used for the exact values
        good = Gear(slot="Head", set_name="Hunter of Glacial Forest", level=15, rarity=5, main=Stat("HP", "705"),
                    subs=[Stat("SPD", "2.3", 1)])
        other = {"level": 15, "_flat": {"props": [{"type": "HPDelta", "value": 705.6}, {"type": "CriticalChance", "value": 0.1}]}}
        self.assertEqual(convert.gear_relic(self.assets, good, "r", "1212", "104", other).subs, {"spd": 2.3})


if __name__ == "__main__":
    unittest.main()
