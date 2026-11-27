"""Character definitions checked against hand-computed numbers (and Fribbels' own fixtures where they exist).

The ability multipliers come from the game data; the arithmetic that turns them into damage is written out in the
comments, so a wrong index or a missing condition in a definition shows up here.
"""

from __future__ import annotations

import dataclasses
import unittest
from contextlib import contextmanager
from unittest import mock

from test_parsers import load_assets

from bot.calc import Relic, evaluate, registry
from bot.calc.gamedata import GameData
from bot.calc.defs.characters.jing_yuan import lightning_lord_order
from bot.calc.model import AshHit, Enemies, EnemiesAtLeast, TeamEidolon, TeamHas, ashblazing_stacks


def node_sum(gd: GameData, cid: str, variant: int, key: str) -> float:
    return sum(n.get(key, 0.0) for n in gd.stat_nodes(cid, variant).values())


def per_use(ev) -> dict[str, float]:
    return {a["key"]: a["per_use"] for a in ev.abilities}


@contextmanager
def rotation(cid: str, rot: list[str]):
    """Scores character `cid` with another combo (to look at an ability its default combo does not use)."""
    defs = registry.characters()
    with mock.patch.dict(defs, {cid: dataclasses.replace(defs[cid], rotation=rot)}):
        yield


class _Ctx:
    """The two context reads the new conditions use."""

    def __init__(self, members: dict, enemies: int, toggles: dict | None = None):
        self.members, self.enemies, self.toggles = members, enemies, toggles or {}

    def toggle(self, tid):
        return self.toggles[tid]

    def team_eidolon(self, cid):
        return self.members.get(str(cid).split("b")[0])


class Conditions(unittest.TestCase):
    def test_enemy_count_and_team(self):
        ctx = _Ctx({"1014": 0, "1509": 5}, 3)
        self.assertEqual(Enemies().resolve(ctx), 3.0)
        self.assertTrue(EnemiesAtLeast(2).check(ctx))
        self.assertFalse((~EnemiesAtLeast(4)).check(_Ctx({}, 5)))
        self.assertTrue(TeamHas("1509").check(ctx))
        self.assertTrue(TeamHas("1509", 5).check(ctx))
        self.assertFalse(TeamHas("1509", 6).check(ctx))
        self.assertFalse(TeamHas("1005").check(ctx))
        self.assertTrue(TeamHas("1014b1").check(ctx))  # a reworked kit counts as its character
        self.assertEqual(TeamEidolon("1509").resolve(ctx), 5.0)
        self.assertEqual(TeamEidolon("1005").resolve(ctx), -1.0)
        self.assertEqual(TeamEidolon("1005", absent=0).resolve(ctx), 0.0)

    def test_ashblazing_gain(self):
        """A "gain" entry adds stacks without a hit; the first stack count comes from the first real hit."""
        self.assertAlmostEqual(ashblazing_stacks([AshHit("gain", count=3), AshHit("single")], 1), 0.06 * 4)
        self.assertEqual(ashblazing_stacks([AshHit("gain", count=3)], 1), 0.0)

    def test_jing_yuan_lightning_lord_order(self):
        """Fribbels' Jing Yuan getHitMulti: 1 enemy, 5 hits: 1..5 stacks, mean 3; 3 enemies, 5 of 10 hits on the
        target: 2 + 2 x 5 misses = 12 -> 8 on every hit; 3 enemies, 3 hits (min 3 Hits Per Action): 2, 5, 8."""
        def multi(n, hits, per_action):
            ctx = _Ctx({}, n, {"talentAttacks": hits, "talentHitsPerAction": per_action})
            return ashblazing_stacks(lightning_lord_order(ctx), n)
        self.assertAlmostEqual(multi(1, 5, 10), 0.06 * 3)
        self.assertAlmostEqual(multi(3, 5, 10), 0.06 * 8)
        self.assertAlmostEqual(multi(3, 3, 3), 0.06 * (2 + 5 + 8) / 3)
        self.assertAlmostEqual(multi(5, 10, 10), 0.06 * (2 + 5 + 8 * 8) / 10)
        self.assertEqual(multi(1, 0, 10), 0.0)


class Characters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()
        cls.gd = GameData(cls.assets)

    def ev(self, cid, eidolon=0, teammates=(), enemies=1, **extra):
        req = {"character": {"id": cid, "eidolon": eidolon}, "teammates": list(teammates),
               "enemy": {"count": enemies}, "speed": False, **extra}
        return evaluate(self.assets, req, [])

    def test_saber_bounces_and_gilgamesh(self):
        """Saber E0: Ultimate = #1 + 10 bounces of #2 split over the enemies; Enhanced Basic adds #4 only on a single
        target; with Gilgamesh the joint follow-up exists and the Ultimate deals 200% (216% at Gilgamesh's E5)."""
        ult = self.gd.skill_params("101403", 10)
        enh = self.gd.skill_params("101408", 6)
        one, three = self.ev("1014"), self.ev("1014", enemies=3)
        self.assertFalse(one.approximate)
        p1, p3 = per_use(one), per_use(three)
        self.assertAlmostEqual(p3["ult"] / p1["ult"], (ult[0] + ult[1] * 10 / 3) / (ult[0] + ult[1] * 10), places=9)
        self.assertAlmostEqual(p3["basic"] / p1["basic"], enh[0] / (enh[0] + enh[3]), places=9)
        self.assertEqual(p1["unique"], 0.0)
        g0 = per_use(self.ev("1014", teammates=[{"id": "1509", "eidolon": 0}]))
        g5 = per_use(self.ev("1014", teammates=[{"id": "1509", "eidolon": 5}]))
        self.assertAlmostEqual(g0["ult"] / p1["ult"], 2.0, places=9)
        self.assertAlmostEqual(g5["ult"] / p1["ult"], 2.16, places=9)
        self.assertGreater(g0["unique"], 0.0)
        self.assertAlmostEqual(g5["unique"] / g0["unique"], 4.40 / 4.00, places=9)  # Fribbels' joint FUA literals
        self.assertAlmostEqual(g0["skill"], p1["skill"], places=9)

    def test_asta_scored_and_skill_bounces(self):
        """Asta: scored by SPD as the main character (Fribbels' sort option; she has no combo); her Skill is #1 plus
        4 (E1: 5) extra hits of #1 on random enemies, split over the enemies."""
        ev = self.ev("1009")
        # SPD: 106 base + her Ultimate's 50 SPD (on by default)
        self.assertAlmostEqual(ev.total, self.gd.base_stats("1009", 80, 6)["spd"] + self.gd.skill_params("100903", 10)[0])
        self.assertEqual([a["key"] for a in ev.abilities], ["buff"])
        with rotation("1009", ["basic"]):
            ev = self.ev("1009")
        # Basic ATK: ATK (with her own Talent's 5 Charging stacks) x 100% at Lv. 6
        basic = next(a for a in ev.abilities if a["key"] == "basic")["hits"][0]
        self.assertAlmostEqual(basic["base"], ev.stats["atk"] * self.gd.skill_params("100901", 6)[0], places=6)
        with rotation("1009", ["skill"]):
            s = {(e, n): per_use(self.ev("1009", eidolon=e, enemies=n))["skill"] for e in (0, 1) for n in (1, 3, 5)}
        self.assertAlmostEqual(s[(0, 3)] / s[(0, 1)], (1 + 4 / 3) / (1 + 4), places=9)
        self.assertAlmostEqual(s[(0, 5)] / s[(0, 1)], (1 + 4 / 5) / (1 + 4), places=9)
        self.assertAlmostEqual(s[(1, 3)] / s[(0, 3)], (1 + 5 / 3) / (1 + 4 / 3), places=9)

    def test_himeko_e6_extra_hits(self):
        """Himeko E6: the Ultimate adds 2 hits of 40% of its multiplier on a random enemy, split over the enemies, so
        the multiplier is x(1 + 0.8 / enemies); the slider takes it back to x1."""
        off = {"main.char.e6UltExtraHits": 0}
        for n in (1, 3, 5):
            on, none = per_use(self.ev("1003", 6, enemies=n)), per_use(self.ev("1003", 6, enemies=n, toggles=off))
            self.assertAlmostEqual(on["ult"] / none["ult"], 1 + 2 * 0.40 / n, places=9)
            self.assertAlmostEqual(on["fua"], none["fua"], places=9)
        # below E6 the hits do not exist
        e5 = per_use(self.ev("1003", 5))
        self.assertAlmostEqual(e5["ult"], per_use(self.ev("1003", 5, toggles=off))["ult"], places=9)

    def test_herta_ashblazing_follows_stacks(self):
        """Herta: one Follow-up hit per Talent stack, and the Ashblazing Grand Duke order has as many AoE hits (an
        Ability.ashblazing function of the toggles): k hits on 1 enemy average (1 + ... + k) / k = (k + 1) / 2 stacks."""
        ash = [Relic(uid=s, set_id="115", slot=s, rarity=5, level=15, main=m, main_value=v)
               for s, m, v in (("Head", "hp", 705.6), ("Hands", "atk", 352.8), ("Body", "hp%", 0.432),
                               ("Feet", "hp%", 0.432))]
        b = self.gd.base_stats("1013", 80, 6)["atk"]
        talent = self.gd.skill_params("101304", 10)[1]
        for k in (1, 2, 5):
            req = {"character": {"id": "1013"}, "speed": False, "toggles": {"main.char.fuaStacks": k}}
            ev = evaluate(self.assets, req, ash)
            hit = next(a for a in ev.abilities if a["key"] == "fua")["hits"][0]
            expected = (ev.stats["atk"] + b * 0.06 * (k + 1) / 2) * talent * k
            self.assertAlmostEqual(hit["base"], expected, places=6)

    def test_aglaea_garmentmaker_spd(self):
        """Aglaea A2: + 360% of Garmentmaker's SPD, whose base is 35% of Aglaea's character-screen SPD (a Scale with
        screen=True: her Ultimate's SPD% does not count) plus its SPD stacks; E6 tiers read Garmentmaker's SPD."""
        boots = Relic(uid="feet", set_id="108", slot="Feet", rarity=5, level=15, main="spd", main_value=25.032)
        gd = self.gd
        screen = gd.base_stats("1402", 80, 6)["spd"] + 25.032 + node_sum(gd, "1402", 0, "spd")
        stack = gd.skill_params("1140203", 7)[0]  # E3 raises the memosprite Talent to Lv. 7
        # Garmentmaker's SPD with 2 / 3 / 4 / 6 stacks: 158.9 / 216.1 / 273.3 / 387.7 -> E6 tier 0 / 10 / 30 / 60%
        for stacks, tier in ((2, 0.0), (3, 0.1), (4, 0.3), (6, 0.6)):
            req = {"character": {"id": "1402", "eidolon": 6}, "speed": False,
                   "toggles": {"main.char.memoSpdStacks": stacks}}
            ev = evaluate(self.assets, req, [boots])
            vals = {}
            for e in ev.effects:
                vals[e["source"]] = vals.get(e["source"], 0.0) + e["value"] * bool(e["active"])
            self.assertGreater(ev.stats["spd"], screen)  # the Ultimate's SPD% is a combat buff
            self.assertAlmostEqual(vals["Trace A2 (Garmentmaker base SPD)"], 3.6 * 0.35 * screen, places=6)
            memo = 0.35 * screen + stacks * stack
            self.assertEqual(0.6 if memo >= 320 else 0.3 if memo >= 240 else 0.1 if memo >= 160 else 0.0, tier)
            self.assertAlmostEqual(vals.get("E6", 0.0) - 0.20, tier, places=9)  # E6 also gives 20% RES PEN

    def test_the_herta_e6_by_enemy_count(self):
        """The Herta E6: the Ultimate multiplier gains 400% against one enemy, 140% otherwise (Fribbels)."""
        mult = {}
        for n in (1, 3, 5):
            ev = self.ev("1401", 6, enemies=n)
            ult = next(a for a in ev.abilities if a["key"] == "ult")["hits"][0]
            mult[n] = ult["base"] / ev.stats["atk"]
        self.assertAlmostEqual(mult[1] - mult[3], 4.00 - 1.40, places=9)
        self.assertAlmostEqual(mult[3], mult[5], places=9)


if __name__ == "__main__":
    unittest.main()
