"""Light cone definitions (bot/calc/defs/lightcones): every one resolves at S1 and S5, worn by the main character and
by a teammate, and a few conditions that read the team, the enemy count or the wearer's stats give the right values."""

from __future__ import annotations

import math
import unittest

from test_parsers import load_assets

from bot.calc import evaluate, registry
from bot.calc.gamedata import GameData

# A character of each Path to wear the cone (reviewed kits where there is one; Elation has none yet).
WEARERS = {"Destruction": "1205", "Hunt": "1102", "Erudition": "1013", "Harmony": "1101", "Nihility": "1005",
           "Preservation": "1304", "Abundance": "1203", "Remembrance": "1402", "Elation": "1501"}
TEAMMATES = {**WEARERS, "Remembrance": "1407"}  # the main character below is Aglaea (1402)


def cone_effects(ev, name: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for e in ev.effects:
        if e["owner"].startswith(name) and e["active"]:
            out[e["stat"]] = out.get(e["stat"], 0.0) + e["value"]
    return out


class LightCones(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()
        cls.gd = GameData(cls.assets)

    def test_every_cone_resolves(self):
        for lid, cone in registry.light_cones().items():
            self.assertTrue(cone.source.startswith("src/lib/conditionals/lightcone/"), lid)
            path = self.gd.cone_path(lid)
            for rank in (1, 5):
                main = {"character": {"id": WEARERS[path], "light_cone": {"id": lid, "rank": rank}}}
                team = {"character": {"id": "1402"},
                        "teammates": [{"id": TEAMMATES[path], "light_cone": {"id": lid, "rank": rank}}]}
                for req in (main, team):
                    with self.subTest(cone=lid, rank=rank, teammate="teammates" in req):
                        ev = evaluate(self.assets, req, [])
                        self.assertTrue(math.isfinite(ev.total))
                        for e in ev.effects:
                            self.assertTrue(math.isfinite(e["value"]), e)

    def test_night_on_the_milky_way_counts_enemies(self):
        per = self.gd.cone_params("23000", 1)[1]
        for n in (1, 3, 5):
            ev = evaluate(self.assets, {"character": {"id": "1013", "light_cone": {"id": "23000"}},
                                        "enemy": {"count": n}}, [])
            self.assertAlmostEqual(cone_effects(ev, "Night on the Milky Way")["atk%"], per * n)

    def test_only_silence_remains_needs_two_enemies_or_fewer(self):
        cr = self.gd.cone_params("21003", 1)[1]
        for n, want in ((1, cr), (3, 0.0)):
            ev = evaluate(self.assets, {"character": {"id": "1102", "light_cone": {"id": "21003"}},
                                        "enemy": {"count": n}}, [])
            self.assertAlmostEqual(cone_effects(ev, "Only Silence Remains").get("cr", 0.0), want)

    def test_poised_to_bloom_needs_a_shared_path_with_the_main_character(self):
        cd = self.gd.cone_params("21046", 1)[1]
        mate = [{"id": "1306", "light_cone": {"id": "21046"}}]  # Sparkle, Harmony
        bronya = evaluate(self.assets, {"character": {"id": "1101"}, "teammates": mate}, [])
        seele = evaluate(self.assets, {"character": {"id": "1102"}, "teammates": mate}, [])
        self.assertAlmostEqual(cone_effects(bronya, "Poised to Bloom")["cd"], cd)
        self.assertNotIn("cd", cone_effects(seele, "Poised to Bloom"))

    def test_see_you_at_the_worlds_end_counts_elation_and_aha(self):
        per, aha = self.gd.cone_params("22009", 1)
        ev = evaluate(self.assets, {"character": {"id": "1501", "light_cone": {"id": "22009"}},
                                    "teammates": [{"id": "1511"}, {"id": "1102"}]}, [])
        self.assertAlmostEqual(cone_effects(ev, "See You at the World's End!")["cd"], 2 * per + aha)

    def test_fly_into_a_pink_tomorrow_only_on_the_trailblazer(self):
        p = self.gd.cone_params("22006", 1)
        tb = evaluate(self.assets, {"character": {"id": "8007", "light_cone": {"id": "22006"}}}, [])
        other = evaluate(self.assets, {"character": {"id": "1402", "light_cone": {"id": "22006"}}}, [])
        self.assertAlmostEqual(cone_effects(tb, "Fly Into a Pink Tomorrow")["dmg"], p[1] + p[2])
        self.assertEqual(cone_effects(other, "Fly Into a Pink Tomorrow"), {})

    def test_max_energy_cones(self):
        energy = float(self.gd.character("1205").get("max_sp"))
        p = self.gd.cone_params("23062", 1)
        ev = evaluate(self.assets, {"character": {"id": "1205", "light_cone": {"id": "23062"}}}, [])
        self.assertAlmostEqual(cone_effects(ev, "I Am As You Behold")["dmg"], min(p[5], energy * p[2]))
        p = self.gd.cone_params("21034", 1)
        energy = float(self.gd.character("1013").get("max_sp"))
        ev = evaluate(self.assets, {"character": {"id": "1013", "light_cone": {"id": "21034"}}}, [])
        self.assertAlmostEqual(cone_effects(ev, "Today Is Another Peaceful Day")["dmg"], min(p[1], energy) * p[0])

    def test_destinys_threads_steps_on_full_def(self):
        p = self.gd.cone_params("21039", 1)
        ev = evaluate(self.assets, {"character": {"id": "1304", "light_cone": {"id": "21039"}}}, [])
        want = min(p[3], math.floor(ev.stats["def"] / p[1]) * p[2])
        self.assertAlmostEqual(cone_effects(ev, "Destiny's Threads Forewoven")["dmg"], want)

    def test_to_evernights_stars_reaches_the_main_memosprite(self):
        pen = self.gd.cone_params("23049", 1)[1]
        ev = evaluate(self.assets, {"character": {"id": "1402"},
                                    "teammates": [{"id": "1407", "light_cone": {"id": "23049"}}]}, [])
        effs = [e for e in ev.effects if e["owner"].startswith("To Evernight's Stars") and e["stat"] == "def_pen"]
        self.assertEqual([(e["target"], round(e["value"], 6)) for e in effs], [("ally_memo", round(pen, 6))])


if __name__ == "__main__":
    unittest.main()
