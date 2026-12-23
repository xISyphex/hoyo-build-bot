import io
import json
import unittest
from unittest import mock

from PIL import Image, ImageChops

import records_fakes as F
from bot import records as R
from bot.models import CharacterBuild, Weapon
from bot.records_card import W, draw_records


def build(cid, cons, refinement):
    return CharacterBuild("hsr", str(cid), "", 80, 5, "", cons, None, [], [], Weapon("", 80, refinement, 5), [], [])


class ModesTest(unittest.TestCase):
    def test_modes_in_the_order_typed(self):
        self.assertEqual(R.parse_modes("hsr", "pf moc"), (["pf", "moc"], []))
        self.assertEqual(R.parse_modes("zzz", "DA, sd"), (["da", "sd"], []))
        self.assertEqual(R.parse_modes("genshin", "it abyss"), (["theater", "abyss"], []))

    def test_nothing_typed_means_every_mode(self):
        self.assertEqual(R.parse_modes("hsr", None)[0], ["moc", "pf", "apoc", "aa"])
        self.assertEqual(R.parse_modes("zzz", "all")[0], ["sd", "da"])

    def test_unknown_words_are_reported(self):
        self.assertEqual(R.parse_modes("hsr", "moc sd"), (["moc"], ["sd"]))

    def test_copies_label(self):
        self.assertEqual(R.copies_label("hsr", R.Member("1", None, copies=2, weapon_copies=1)), "E2S1")
        self.assertEqual(R.copies_label("genshin", R.Member("1", None, copies=0)), "C0")
        self.assertEqual(R.copies_label("zzz", R.Member("1", None, copies=6, weapon_copies=1)), "M6W1")


class ReadersTest(unittest.TestCase):
    def test_memory_of_chaos(self):
        rec = R.hsr_moc(F.moc())
        self.assertEqual(dict(rec.headline), {"Stars": "36 / 36", "Starward": "3", "Cycles": "7"})
        self.assertEqual([t.label for t in rec.teams], ["Node 1", "Node 2", "Starward"])
        self.assertEqual(rec.teams[0].members[0].copies, 2)

    def test_two_nodes_without_starward(self):
        data = F.pf()
        data.floors[0].node_3 = None
        rec = R.hsr_pf(data)  # Starward not played: shown with its enemies, when the game data has them (see settle)
        self.assertEqual([(t.label, t.attempted) for t in rec.teams], [("Node 1", True), ("Node 2", True), ("Starward", False)])
        R.settle(rec)
        self.assertEqual([t.label for t in rec.teams], ["Node 1", "Node 2"])

    def test_starward_shown_whenever_it_was_played(self):
        self.assertEqual(dict(R.hsr_pf(F.pf()).headline)["Starward"], "2")
        self.assertEqual(dict(R.hsr_apoc(F.apoc()).headline)["Starward"], "0")  # played, no stars earned
        data = F.pf()
        data.floors[0].node_3, data.starward_stars = None, 0
        self.assertNotIn("Starward", dict(R.hsr_pf(data).headline))

    def test_scores(self):
        self.assertEqual(dict(R.hsr_pf(F.pf()).headline)["Score"], "114,632")
        self.assertEqual(R.hsr_apoc(F.apoc()).teams[1].chips, [("score", "3,720")])
        self.assertNotIn("Floor", dict(R.hsr_apoc(F.apoc()).headline))  # the season line already names it

    def test_anomaly_arbitration_knights_then_king(self):
        rec = R.hsr_aa(F.aa())
        self.assertEqual([t.label for t in rec.teams], ["Knight I", "Knight II", "Knight III", "Plight"])
        self.assertEqual([t.enemies[0].name for t in rec.teams],  # HoYoLAB's names until the game data has them
                         ["Wolf Knight", "Lion Knight", "Stag Knight", "Sovereign of Thrones"])
        self.assertEqual([t.key for t in rec.teams], ["1|K1", "2|K2", "3|K3", ":plight|PLIGHT"])
        self.assertEqual(rec.teams[3].left, [("Cycles", "4")])
        self.assertTrue(rec.teams[3].plight)
        self.assertEqual(dict(rec.headline), {"Stars": "9", "Cycles": "7"})  # the knights only
        self.assertEqual([t.stage for t in rec.teams], ["", "", "", "King"])

    def test_zzz_ranking(self):
        sd, da = R.zzz_sd(F.sd()), R.zzz_da(F.da())
        self.assertEqual(dict(sd.headline)["Top"], "4.21%")
        self.assertEqual(dict(da.headline)["Top"], "2.8%")
        self.assertEqual(sd.teams[0].chips, [("rating", "S"), ("score", "31,890"), ("time", "1:44")])
        self.assertEqual((sd.season_id, sd.teams[2].key), ("62059", "62059053"))  # to look the bosses up by
        self.assertEqual(len(da.teams), 4)
        self.assertEqual((sd.teams[0].bangboo.rarity, sd.teams[1].bangboo), (5, None))
        self.assertEqual(da.teams[0].bangboo.level, 60)
        self.assertEqual((da.teams[3].stage, da.teams[3].label), ("Adversity Mode", "Adversity"))
        self.assertEqual(da.teams[3].enemies, [R.Enemy("Notorious - Miasma Priest")])  # HoYoLAB's, until the game data's
        self.assertEqual([t.key for t in da.teams], ["name:notoriousdeadendbutcher|1", "name:notoriousmarionette|2",
                                                     "name:notoriouspompey|3", "adversity-name:notoriousmiasmapriest|adversity"])
        self.assertEqual((da.season_id, da.starts), ("", "2026-10-13"))  # the fakes have no zone id: found by the day
        self.assertEqual((da.teams[3].left, da.teams[3].right), ([("Stars", "2/3")], [("Top", "0.16%")]))
        self.assertEqual(dict(da.headline)["Score"], "60,120")

    def test_genshin(self):
        self.assertEqual(len(R.gi_abyss(F.abyss()).teams), 6)
        self.assertEqual([t.label for t in R.gi_theater(F.theater()).teams], ["Act 9", "Act 10"])
        self.assertEqual(R.gi_stygian(F.stygian()).teams[0].members[0].copies, 2)

    def test_no_runs(self):
        data = F.moc()
        data.has_data = False
        self.assertIn("No Memory of Chaos runs", R.hsr_moc(data).empty)

    def test_weapon_copies_come_from_builds(self):
        rec = R.hsr_moc(F.moc())
        R.fill_copies([rec], [build(1407, 2, 1)])
        self.assertEqual(R.copies_label("hsr", rec.teams[0].members[0]), "E2S1")
        self.assertEqual(R.copies_label("hsr", rec.teams[0].members[1]), "E0")  # weapon unknown

    def test_outfit_from_builds(self):
        import dataclasses
        rec = R.hsr_moc(F.moc())
        R.fill_copies([rec], [dataclasses.replace(build(1407, 2, 1), outfit_icon="outfit.png")])
        self.assertEqual(rec.teams[0].members[0].icon_url, "outfit.png")

    def test_season_dates(self):
        self.assertEqual(R.hsr_moc(F.moc()).season, "Lupine Moon · 6 Oct – 17 Nov")
        self.assertEqual(R.gi_abyss(F.abyss()).season, "Floor 12 · 9 / 9★ · 16 Sep – 16 Oct")
        self.assertEqual(R.zzz_da(F.da()).season, "13 Oct – 27 Oct")
        self.assertEqual(R.gi_theater(F.theater()).season, "1 Oct – 1 Nov")
        # An Asia 4:00 reset is 20:00 UTC the day before, and still shows as its own day
        self.assertEqual(R._dates(1760126400, 1762718400), "11 Oct – 10 Nov")  # 2025-10-10/11-09 20:00 UTC
        data = F.stygian()
        del data[0].season.start_at
        self.assertEqual(R.gi_stygian(data).season, "Season 3")  # no dates: just the name


class DrawTest(unittest.TestCase):
    def test_draws_every_game(self):
        for game, recs in (
            ("hsr", [R.hsr_moc(F.moc()), R.hsr_aa(F.aa()), R.Record("pf", "Pure Fiction", empty="No runs.")]),
            ("zzz", [R.zzz_sd(F.sd()), R.zzz_da(F.da())]),
            ("genshin", [R.gi_abyss(F.abyss())]),
        ):
            img = Image.open(io.BytesIO(draw_records(game, "800069903", recs, {})))
            self.assertEqual(img.width, W)
            self.assertGreater(img.height, 300)

    def test_boss_art_and_medal_pictures(self):
        rec = R.hsr_aa(F.aa())
        rec.teams[3].art, rec.medal = "boss.png", "medal.png"
        pics = {"boss.png": Image.new("RGBA", (300, 400), (200, 40, 40, 255)), "medal.png": Image.new("RGBA", (64, 64), (250, 200, 60, 255))}
        img = Image.open(io.BytesIO(draw_records("hsr", "800069903", [rec], pics)))
        self.assertEqual(img.width, W)

    def test_every_rating_plate(self):
        from bot import card, record_icons
        card.FONTS = card.FONTS or card.Fonts()
        for letter in ("S+", "S", "A", "B"):
            self.assertEqual(record_icons.rating(letter, 24, card.FONTS.main).height, 24)


if __name__ == "__main__":
    unittest.main()


class ZzzDashboardTest(unittest.TestCase):
    def test_top_percent_reads_as_a_number(self):
        from bot.records_zzz import _percent
        self.assertEqual(_percent("0.84%"), 0.84)
        self.assertEqual(_percent("-"), 100.0)

    def test_score_tiers_per_mode(self):
        from bot.records_zzz import score_tier
        self.assertEqual([score_tier("sd", v) for v in ("51,000", "25,000", "24,999")], ["platinum", "gold", "purple"])
        self.assertEqual([score_tier("da", v) for v in ("65,000", "20,000", "14,000", "13,999")],
                         ["platinum", "gold", "purple", "blue"])


ICONS = "Assets/NapResources/UI/Sprite/A1DynamicLoad/IconBossGeneral/UnPacker/"
CARDS = "UI/Sprite/A1DynamicLoad/BossCard/UnPacker/BossCardLv04/"


def _zzz_monster(mid, name, image, hp):
    return {"id": mid, "name": name, "image": CARDS + image, "stats": {"hp": hp, "attack": 1}}


def _shiyu(zone, boss_hp=50615124.48):
    """A Shiyu Defense season file as Hakushin writes it: a frontier, then the final one's three battles."""
    battle = lambda n, icon, monsters: {"name": f"Room {n}", "stage_num": 5, "monster_level": 70, "goal_type": 2,  # noqa: E731
                                        "layer_room": {f"{zone}05{n}": {"monster_icon": ICONS + icon, "monster_list": monsters}}}
    return {"id": zone, "zone": {
        f"{zone}04": {"name": "Fourth Frontier", "stage_num": 4, "monster_level": 65, "goal_type": 0, "layer_room": {
            "1": {"monster_icon": ICONS + "IconMonster_MiasmaTerrorBird.png",
                  "monster_list": {"31262": _zzz_monster(1, "Terror Bird", "Monster_MiasmaTerrorBird.png", 9)}}}},
        f"{zone}05": {"name": "", "stage_num": 5, "monster_level": 0, "goal_type": 3, "layer_room": {}},
        f"{zone}051": battle(1, "IconMonster_Sentinel.png", {
            "31303": _zzz_monster(20026, "Miasmic - Frenzied Maniac", "Monster_MiasmaFrenziedManiac.png", 4276096.11),
            "31531": _zzz_monster(30048, "Airspace Sentinel", "Monster_Sentinel.png", boss_hp)}),
        f"{zone}052": battle(2, "", {  # no icon: the one with the most HP
            "31491": _zzz_monster(20034, "Mushussu", "Monster_Mushussu.png", 10698745),
            "31214": _zzz_monster(300372, "Miasmic - Doppelganger - The Defector", "Monster_X.png", 52688086)}),
    }}


def _assault(regular, hard):
    """A Deadly Assault season file: Adversity Mode (zone type 1002), then the three regular bosses (1001)."""
    def zone(n, name, vid, mid, image, hp):
        return {"name": name, "stage_num": n, "monster_level": 70, "goal_type": 2, "layer_room": {
            "r": {"monster_icon": ICONS + "Icon" + image, "monster_list": {vid: _zzz_monster(mid, name, image, hp)}}}}
    return {"id": 690501, "modes": [
        {"id": 690502, "zone_type": 1002, "zone": {"69050201": zone(1, *hard)}},
        {"id": 690501, "zone_type": 1001, "zone": {f"6905010{i}": zone(i, *b) for i, b in enumerate(regular, 1)}}]}


class ZzzEnemiesTest(unittest.TestCase):
    KUSARIKKU = ("Kusarikku", "31711", 40010, "Monster_Larval.png", 26755094.34)
    REVENANT = ("Infernal Revenant", "31635", 30052, "Monster_SymbioticEtherealSinner.png", 22538010.33)
    PHAETHON = ("Phaethon of the Scorched Horizon", "31431", 40005, "Monster_Mutant.png", 23723285.715)
    GIRTABLULLU = ("Integrated - Girtablullu", "31662", 40009, "Monster_Girtablu_HC.png", 37045515.24)

    def test_shiyu_defense_final_battles_by_their_boss(self):
        from bot.zzz_enemies import season_bosses
        found = season_bosses("sd", _shiyu(62061))
        # the final frontier's battles only, by layer id and by place
        self.assertEqual(found.keys(), {"62061051", "62061052", "battle:1", "battle:2", "_waves"})
        self.assertIs(found["battle:2"], found["62061052"])
        art = "https://static.nanoka.cc/assets/zzz/Monster_Sentinel.webp"
        self.assertEqual(found["62061051"], [{"id": 31531, "monster": 30048, "name": "Airspace Sentinel", "level": 70,
                                              "hp": 50615124, "art": art, "icon": art, "rank": "boss",
                                              "weak": [], "resist": []}])
        self.assertEqual(found["62061052"][0]["name"], "Miasmic - Doppelganger - The Defector")
        self.assertEqual(found["_waves"].keys(), {"62061051", "62061052", "battle:1", "battle:2"})
        self.assertNotIn("_waves", season_bosses("sd", _shiyu(62061), waves=False))

    # Shiyu Defense 62062's first final battle, as Hakushin's 3.4 data has it (en/shiyu/62062.json): its four kinds of
    # monster with their HP in that room, over three waves
    CONQUEROR_ROOM = {"monster_icon": ICONS + "IconMonster_HACMecha.png", "waves_num": 3, "monster_list": {
        "31721": {"id": 30055, "name": "Conqueror", "image": CARDS[:-3] + "03/Monster_HACMecha.png",
                  "stats": {"hp": 47050644.87}},
        "31552": {"id": 20019, "name": "City Guardboo", "image": CARDS[:-3] + "02/Monster_BangbooBattleMecha.png",
                  "stats": {"hp": 8657794.125}},
        "31622": {"id": 10024, "name": "Airspace Patrolboo", "image": CARDS[:-3] + "01/Monster_BangbooPatrolMecha.png",
                  "stats": {"hp": 1617253.875}},
        "31612": {"id": 10035, "name": "Special Anti-Riotboo", "image": CARDS[:-3] + "01/Monster_Sapper.png",
                  "stats": {"hp": 1617253.875}}}}

    def test_shiyu_defense_battle_lists_every_enemy(self):
        from bot.zzz_enemies import add_changes, season_bosses
        season = {"id": 62062, "zone": {"62062051": {"name": "Room 1", "stage_num": 5, "monster_level": 70, "goal_type": 2,
                                                     "layer_room": {"62062051": self.CONQUEROR_ROOM}}}}
        found = season_bosses("sd", season)
        rows = found["_waves"]["62062051"]
        self.assertEqual(len(rows), 1)  # the data lists the room's monsters, not each wave's
        self.assertEqual(rows[0]["waves"], 3)
        self.assertEqual([(e["name"], e["hp"], e["rank"]) for e in rows[0]["enemies"]],
                         [("Conqueror", 47050645, "boss"), ("City Guardboo", 8657794, "elite"),
                          ("Airspace Patrolboo", 1617254, ""), ("Special Anti-Riotboo", 1617254, "")])
        self.assertIs(rows[0]["enemies"][0], found["62062051"][0])  # the boss's one dict: its HP change shows in its row
        add_changes("sd", found, [("62061", "2 Oct", {"final": [{"id": 31721, "hp": 35692903}]})])
        self.assertAlmostEqual(rows[0]["enemies"][0]["change"], 31.82, 2)
        rec = R.zzz_sd(F.sd())
        rec.teams[0].key = "62062051"
        R.set_enemies(rec, found)
        wave = rec.teams[0].waves[0]
        self.assertEqual((wave.waves, [e.rank for e in wave.enemies]), (3, ["boss", "elite", "", ""]))
        self.assertEqual(round(wave.enemies[0].change, 1), 31.8)
        self.assertEqual(rec.teams[1].waves, [])

    def test_deadly_assault_by_name_and_place(self):
        from bot.zzz_enemies import season_bosses
        found = season_bosses("da", _assault([self.KUSARIKKU, self.REVENANT, self.PHAETHON], self.GIRTABLULLU))
        self.assertEqual(found["2"][0]["name"], "Infernal Revenant")
        self.assertIs(found["name:kusarikku"][0], found["1"][0])
        self.assertEqual(found["adversity"][0]["hp"], 37045515)
        self.assertIn("adversity-name:integratedgirtablullu", found)
        self.assertNotIn("name:integratedgirtablullu", found)  # Adversity Mode's boss isn't a regular one
        rec = R.zzz_da(F.da())
        rec.teams[0].key = "name:nobodyknown|1"  # a name the game data doesn't know: by place
        rec.teams[1].key = "name:kusarikku|2"  # a known name first
        R.set_enemies(rec, found)
        self.assertEqual([t.enemies[0].name for t in rec.teams],
                         ["Kusarikku", "Kusarikku", "Phaethon of the Scorched Horizon", "Integrated - Girtablullu"])  # Adversity: by place
        self.assertEqual((rec.teams[0].enemies[0].level, rec.teams[0].enemies[0].hp), (70, 26755094))

    # boss_adjust's level rows as every 3.4 Deadly Assault season file has them: (first row, last row, hp, points)
    LEVELS = [(1001, 1004, 1200, 1000), (1005, 1008, 1700, 1200), (1009, 1012, 2200, 1800), (1013, 1016, 2500, 2400),
              (1017, 1020, 3000, 2600), (1021, 1023, 5000, 2600), (1024, 1029, 5000, 2700),
              (1301, 1304, 3600, 750), (1305, 1308, 3600, 1000), (1309, 1310, 3600, 1500), (1311, 1314, 6000, 3500),
              (1315, 1315, 8000, 3500), (1316, 1322, 10000, 3500), (1323, 1324, 10000, 4000),
              (2001, 2001, 5000, 200), (2002, 2002, 16000, 200)]  # the last: another mode's

    def test_deadly_assault_hp_over_all_levels(self):
        """Deadly Assault 690511 (2 Dec 2026) from Hakushin's 3.4 data: each room's HP is one level's (Integrated -
        Kusarikku's 38,858,029 is Adversity Mode's Lv.24, 10,000 in boss_adjust); the boss's HP is all its levels'
        together, as zzz.nanoka.cc's "1~24" column has it: 613,956,869."""
        from bot.zzz_enemies import ADVERSITY, REGULAR, level_ratios, season_bosses
        newborn = ("Newborn Chain", "31821", 40013, "Monster_Transgressor.png", 40958463.779999994)
        phaethon = ("Phaethon of the Scorched Horizon", "31431", 40005, "Monster_Mutant.png", 25786180.125)
        truvia = ("Etheric Other - Truvia", "31734", 40012, "Monster_HollowVenger.png", 30270529.44)
        kusarikku = ("Integrated - Kusarikku", "31714", 40018, "Monster_Larval_EX.png", 38858029.74)
        season = _assault([newborn, phaethon, truvia], kusarikku)
        season["boss_adjust"] = {str(k): {"hp": hp, "atk": 0, "points": pts}
                                 for a, b, hp, pts in self.LEVELS for k in range(a, b + 1)}
        self.assertEqual((len(level_ratios(season, REGULAR)), len(level_ratios(season, ADVERSITY))), (29, 24))
        self.assertEqual(sum(r["points"] for k, r in season["boss_adjust"].items() if k.startswith("13")), 60000)
        found = season_bosses("da", season)
        self.assertEqual([found[k][0]["hp"] for k in ("1", "2", "3", "adversity")],
                         [357976973, 225371214, 264564427, 613956869])
        self.assertNotIn("_waves", found)  # the boss alone in its room: its own screen, as before
        del season["boss_adjust"]  # no levels in the file: the room's HP alone
        self.assertEqual(season_bosses("da", season)["adversity"][0]["hp"], 38858030)

    def test_weaknesses_and_resistances(self):
        """Deadly Assault 690521 (18 Dec 2026) as Hakushin's 3.4 data has it: the monster's own "element" (1 weak, -1
        resists), else the room's monster_weakness and monster_resistance (Adversity Mode's boss has all 0)."""
        from bot.zzz_enemies import elements, season_bosses
        ye = {"ice": 1, "fire": 0, "electric": -1, "ether": 0, "physical": 1, "wind": 1}
        self.assertEqual(elements({"element": ye}), (["Physical", "Ice", "Wind"], ["Electric"]))
        room = {"monster_weakness": {"201": "Fire", "203": "Electric"}, "monster_resistance": {}}
        zero = {k: 0 for k in ye}
        self.assertEqual(elements({"element": zero}, room), (["Fire", "Electric"], []))
        self.assertEqual(elements({"element": zero}), ([], []))  # an add: never the room's
        self.assertEqual(elements({}, {"monster_weakness": ["Ice"], "monster_resistance": {"1": "Ice", "2": "Ether"}}),
                         (["Ice"], ["Ether"]))
        season = _assault([self.KUSARIKKU, self.REVENANT, self.PHAETHON], self.GIRTABLULLU)
        kelim = season["modes"][1]["zone"]["69050101"]["layer_room"]["r"]
        kelim["monster_list"]["31711"]["element"] = {"ice": -1, "fire": 1, "electric": 0}
        hard = season["modes"][0]["zone"]["69050201"]["layer_room"]["r"]
        hard["monster_list"]["31662"]["element"] = zero
        hard.update(room)
        found = season_bosses("da", season)
        self.assertEqual((found["1"][0]["weak"], found["1"][0]["resist"]), (["Fire"], ["Ice"]))
        self.assertEqual((found["adversity"][0]["weak"], found["adversity"][0]["resist"]), (["Fire", "Electric"], []))
        self.assertEqual((found["2"][0]["weak"], found["2"][0]["resist"]), ([], []))
        rec = R.zzz_da(F.da())
        R.set_enemies(rec, found)
        self.assertEqual((rec.teams[0].enemies[0].weak, rec.teams[0].enemies[0].resist), (["Fire"], ["Ice"]))
        self.assertEqual(rec.teams[3].enemies[0].weak, ["Fire", "Electric"])

    def test_draws_weaknesses_beside_the_boss(self):
        from bot.records_zzz import _foes_h
        from bot.zzz_enemies import element_icon
        pic = Image.new("RGBA", (484, 668), (200, 40, 40, 255))
        icon = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        icon.paste((255, 255, 255, 255), (8, 8, 56, 56))
        images = {"boss.png": pic, element_icon("Fire"): icon, element_icon("Ice"): icon}
        rec = R.zzz_da(F.da())
        for team in rec.teams:
            team.enemies = [R.Enemy("Newborn Chain", "boss.png", 70, 357976973, weak=["Fire"], resist=["Ice"])]
        plain = R.zzz_da(F.da())
        for team in plain.teams:
            team.enemies = [R.Enemy("Newborn Chain", "boss.png", 70, 357976973)]
        self.assertEqual(_foes_h(rec), _foes_h(plain))  # one a side: no taller
        a = Image.open(io.BytesIO(draw_records("zzz", "1300000001", [rec], images))).convert("RGB")
        b = Image.open(io.BytesIO(draw_records("zzz", "1300000001", [plain], images))).convert("RGB")
        self.assertEqual(a.size, b.size)
        self.assertIsNotNone(ImageChops.difference(a, b).getbbox())  # the marks are drawn
        rec.teams[1].enemies[0].weak = ["Physical", "Ice", "Wind"]  # three on a side (a symbol not loaded: its name)
        self.assertEqual(_foes_h(rec), _foes_h(plain))  # three on a side, one arrow under them: no taller either
        with mock.patch("bot.records_zzz._arrow", wraps=__import__("bot.records_zzz").records_zzz._arrow) as arrow:
            img = Image.open(io.BytesIO(draw_records("zzz", "1300000001", [rec], images)))
        self.assertEqual(img.width, W)
        ups = [c.args[-1] for c in arrow.call_args_list]  # one arrow a side, whatever the number of symbols over it
        self.assertEqual((ups.count(True), ups.count(False)), (len(rec.teams), len(rec.teams)))

    def test_weakness_stacks_always_centred(self):
        """Each side's block (its symbols and the arrow under them) is centred on the picture's height whatever the
        number of symbols, so the two sides line up, and on its side's column, the arrow under the symbols' middle."""
        from bot.records_zzz import _arrow_h, _mark_stack
        box = (12, 8, 452, 208)

        def block(n, left):
            size, spots, (ax, ay) = _mark_stack(n, box, left)
            top, bottom = spots[0][1], ay + _arrow_h(size)
            xs = [cx for cx, _ in spots]
            return size, spots, (ax, ay), (top + bottom) / 2, (min(xs) + max(xs)) / 2
        mid_y = (box[1] + box[3]) / 2
        one, three = block(1, True), block(3, True)
        self.assertAlmostEqual(one[3], three[3], delta=0.5)  # 1 and 3 symbols: the same vertical centre
        self.assertAlmostEqual(one[3], mid_y, delta=0.5)  # the middle of the picture
        self.assertAlmostEqual(block(2, False)[3], one[3], delta=0.5)  # the right side's lines up with the left's
        for left in (True, False):
            for n in (1, 2, 3, 5, 9):
                size, spots, (ax, ay), _, mid_x = block(n, left)
                self.assertAlmostEqual(ax, mid_x, delta=0.5)  # the arrow under the symbols' middle
                self.assertGreater(ay, max(top for _, top in spots))  # and under them
        self.assertAlmostEqual(block(1, True)[4], block(3, True)[4], delta=0.5)  # the same column on one side
        self.assertAlmostEqual(block(1, True)[4] - box[0], box[2] - block(1, False)[4], delta=0.5)  # mirrored

    def test_shiyu_draws_no_weaknesses(self):
        """The marks are Deadly Assault's only: Shiyu Defense's card is the same with or without them."""
        from bot.records_zzz import FOE_H, _foes_h
        from bot.zzz_enemies import element_icon, season_bosses
        pic = Image.new("RGBA", (484, 668), (200, 40, 40, 255))
        room = dict(self.CONQUEROR_ROOM, monster_list=dict(self.CONQUEROR_ROOM["monster_list"]))
        room["monster_list"]["31721"] = dict(room["monster_list"]["31721"], element={"fire": 1, "electric": 1, "ice": -1})
        season = {"id": 62062, "zone": {"62062051": {"name": "Room 1", "stage_num": 5, "monster_level": 70, "goal_type": 2,
                                                     "layer_room": {"62062051": room}}}}
        found = season_bosses("sd", season)
        rec = R.zzz_sd(F.sd())
        rec.teams[0].key = "62062051"
        R.set_enemies(rec, found)
        self.assertEqual((rec.teams[0].enemies[0].weak, rec.teams[0].enemies[0].resist), (["Fire", "Electric"], ["Ice"]))
        self.assertEqual(rec.teams[0].waves[0].enemies[1].weak, [])  # the adds keep their own (none here)
        bare = R.zzz_sd(F.sd())
        bare.teams[0].key = "62062051"
        R.set_enemies(bare, season_bosses("sd", {"id": 62062, "zone": {"62062051": dict(
            season["zone"]["62062051"], layer_room={"62062051": self.CONQUEROR_ROOM})}}))
        self.assertEqual(_foes_h(rec), _foes_h(bare))  # no room made for them
        images = {e.art: pic for e in rec.teams[0].waves[0].enemies}
        icon = Image.new("RGBA", (64, 64), (255, 255, 255, 255))
        images.update({element_icon(n): icon for n in ("Fire", "Electric", "Ice")})
        with mock.patch("bot.records_zzz._mark") as mark:
            a = Image.open(io.BytesIO(draw_records("zzz", "1300000001", [rec], images)))
            b = Image.open(io.BytesIO(draw_records("zzz", "1300000001", [bare], images)))
            self.assertEqual(a.width, W)
            self.assertEqual(a.size, b.size)
            for team in rec.teams:  # nor on a battle drawn with its boss alone (no rows)
                team.waves = []
            self.assertEqual(_foes_h(rec), FOE_H)
            draw_records("zzz", "1300000001", [rec], images)
        mark.assert_not_called()  # not drawn

    def test_seasons_found_and_ordered(self):
        from bot.zzz_enemies import earlier_seasons, find_season
        index = {"69040": {"live_begin": "2026-07-03 04:00:00"}, "69041": {"live_begin": "2026-07-17 04:00:00"},
                 "690421": {"live_begin": "2026-07-29 04:00:00"}, "690501": {"live_begin": "2026-11-20 04:00:00"},
                 "690511": {"begin": "2026-10-21 04:00:00"}}  # a beta's: after the live ones, whatever its date
        self.assertEqual(find_season(index, "690501"), "690501")
        self.assertEqual(find_season(index, 69050), "690501")
        self.assertEqual(find_season(index, "", "2026-11-20"), "690501")
        self.assertEqual(find_season(index, "1", "2026-01-01"), "")
        self.assertEqual(earlier_seasons(index, "690501"),
                         [("690421", "29 Jul · v3.1"), ("69041", "17 Jul · v3.0"), ("69040", "3 Jul · v3.0")])
        self.assertEqual(earlier_seasons({"62060": {"begin": "2026-10-30 04:00:00"}, "62061": {}, "620631": {}}, "62061"),
                         [("62060", "30 Oct · v3.3")])

    def test_game_version_by_date(self):
        from bot.zzz_enemies import game_version, season_label
        self.assertEqual(game_version("2026-10-09"), "3.2")
        self.assertEqual(game_version("2026-10-21"), "3.3")  # its first day
        self.assertEqual(game_version("2025-09-03"), "2.1")
        self.assertEqual(game_version("2024-07-04 04:00:00"), "1.0")
        self.assertEqual(game_version("2024-07-03"), "")  # before release
        self.assertEqual(game_version("2027-03-01"), "")  # past the last known version: not guessed
        self.assertEqual(season_label("2026-11-06"), "6 Nov · v3.3")
        self.assertEqual(season_label("2023-01-01"), "1 Jan")  # the date alone
        self.assertEqual(season_label(""), "")

    def test_hp_change_since_the_boss_last_came(self):
        from bot.zzz_enemies import add_changes, season_bosses, season_slots
        now = season_bosses("sd", _shiyu(62061))
        before = season_slots("sd", _shiyu(62060, boss_hp=40492099.58))
        self.assertEqual(before.keys(), {"final"})
        add_changes("sd", now, [("62060", "30 Oct", before)])
        sentinel, defector = now["62061051"][0], now["62061052"][0]
        self.assertEqual((round(sentinel["change"], 2), sentinel["prev_season"]), (25.0, "30 Oct"))
        self.assertAlmostEqual(defector["change"], 0)
        # Deadly Assault: regular bosses with regular bosses, Adversity Mode's with its own; the latest season wins
        found = season_bosses("da", _assault([self.KUSARIKKU, self.REVENANT, self.PHAETHON], self.GIRTABLULLU))
        older = season_slots("da", _assault([(*self.KUSARIKKU[:4], 22124405), self.PHAETHON, self.PHAETHON],
                                            ("Kusarikku", "31711", 40010, "Monster_Larval.png", 1)))
        newer = {"boss": [{"id": 1, "monster": 30052, "name": "Infernal Revenant", "hp": 19464645}]}
        add_changes("da", found, [("690491", "6 Nov", newer), ("690471", "9 Oct", older)])
        self.assertAlmostEqual(found["1"][0]["change"], 20.9302, 3)  # same variant, a season further back
        self.assertEqual(found["name:kusarikku"][0]["prev_season"], "9 Oct")  # the same boss under its name
        self.assertAlmostEqual(found["2"][0]["change"], 15.7895, 3)  # same monster, another variant
        self.assertNotIn("change", found["adversity"][0])  # never in Adversity Mode before
        rec = R.zzz_da(F.da())
        R.set_enemies(rec, found)
        self.assertEqual((round(rec.teams[0].enemies[0].change, 1), rec.teams[0].enemies[0].prev_season), (20.9, "9 Oct"))

    def test_cached_lookup(self):
        import asyncio
        import tempfile

        from bot.zzz_enemies import ZzzEnemies

        files = {"manifest.json": {"zzz": {"live": "3.3", "latest": "3.4"}},
                 "zzz/3.3/boss.json": {"690491": {"live_begin": "2026-11-06"}, "690501": {"live_begin": "2026-11-20"}},
                 "zzz/3.3/en/boss/690501.json": _assault([self.KUSARIKKU, self.REVENANT, self.PHAETHON], self.GIRTABLULLU),
                 "zzz/3.3/en/boss/690491.json": _assault([self.REVENANT, self.REVENANT, self.REVENANT], self.GIRTABLULLU)}
        asked = []

        class Resp:
            def __init__(self, body):
                self.status, self.body = (200 if body is not None else 404), body
            async def __aenter__(self): return self  # noqa: E301,E704
            async def __aexit__(self, *a): return False  # noqa: E301,E704
            async def json(self, content_type=None): return self.body  # noqa: E301,E704

        class Session:
            def get(self, url):
                asked.append(url)
                return Resp(files.get(url.split("static.nanoka.cc/")[1]))

        with tempfile.TemporaryDirectory() as tmp:
            found = asyncio.run(ZzzEnemies(tmp).enemies(Session(), "da", "69050", "2026-11-20"))
            self.assertAlmostEqual(found["adversity"][0]["change"], 0)
            self.assertNotIn("change", found["1"][0])  # Kusarikku: never before
            again = asyncio.run(ZzzEnemies(tmp).enemies(Session(), "da", "69050"))  # from the file, nothing asked
            self.assertEqual(again["2"][0]["hp"], 22538010)
            self.assertEqual(len([u for u in asked if "690501" in u]), 1)

    def test_draws_with_bosses(self):
        pic = Image.new("RGBA", (484, 668), (200, 40, 40, 255))
        sd, da = R.zzz_sd(F.sd()), R.zzz_da(F.da())
        for rec in (sd, da):
            for team in rec.teams:
                team.enemies = [R.Enemy("Lord of Saṃvartasthāyi", "boss.png", 70, 52688086)]
            rec.teams[0].enemies[0].change, rec.teams[0].enemies[0].prev_season = -8.5, "30 Oct"
            rec.teams[1].enemies = [R.Enemy("", "gone.png")]  # HoYoLAB's picture only, and it didn't load
            rec.teams[2].enemies = []  # not known at all
            img = Image.open(io.BytesIO(draw_records("zzz", "1300000001", [rec], {"boss.png": pic})))
            self.assertEqual(img.width, W)
            self.assertGreater(img.height, 800, rec.mode)

    def test_draws_shiyu_enemy_rows(self):
        from bot.zzz_enemies import season_bosses
        pic = Image.new("RGBA", (484, 668), (200, 40, 40, 255))
        season = {"id": 62062, "zone": {"62062051": {"name": "Room 1", "stage_num": 5, "monster_level": 70, "goal_type": 2,
                                                     "layer_room": {"62062051": self.CONQUEROR_ROOM}}}}
        found = season_bosses("sd", season)
        found["62062051"][0].update(change=31.8, prev_season="2 Oct · v3.2")
        rec = R.zzz_sd(F.sd())
        rec.teams[0].key = "62062051"
        R.set_enemies(rec, found)
        images = {e.art: pic for e in rec.teams[0].waves[0].enemies}
        plain = Image.open(io.BytesIO(draw_records("zzz", "1300000001", [R.zzz_sd(F.sd())], images)))
        img = Image.open(io.BytesIO(draw_records("zzz", "1300000001", [rec], images)))
        self.assertEqual(img.width, W)
        self.assertGreaterEqual(img.height, plain.height)

    def test_mindscape_button_halves_by_rank(self):
        from bot.records_zzz import _button_parts
        m = R.Member("1191", None, level=60, rarity=5, copies=0, weapon_copies=2, weapon_rarity=4)  # an S-rank agent at M0 with an A-rank W-Engine
        self.assertEqual(_button_parts(m), [("M0", 5), ("W2", 4)])
        m.weapon_copies = m.weapon_rarity = None  # no W-Engine known: the agent's half alone
        self.assertEqual(_button_parts(m), [("M0", 5)])

    def test_hp_change_written_and_coloured(self):
        from bot import card, card_zzz
        from bot.records_zzz import DOWN, SAME, UP, _change
        card.FONTS = card.FONTS or card.Fonts()
        f = card_zzz._rubik(16, 700)
        self.assertEqual(_change(12.5, f), ("+12.5%", UP))
        self.assertEqual(_change(-8, f)[1], DOWN)
        self.assertEqual(_change(0.04, f), ("±0%", SAME))


class HsrPerfectTest(unittest.TestCase):
    def test_max_scores_and_zero_cycles_are_perfect(self):
        from bot.records_hsr import _perfect
        self.assertTrue(_perfect("pf", "score", "40,000"))
        self.assertFalse(_perfect("pf", "score", "40,000", total=True))
        self.assertTrue(_perfect("pf", "score", "120,000", total=True))
        self.assertTrue(_perfect("apoc", "score", "4,000"))
        self.assertTrue(_perfect("apoc", "score", "3,850"))
        self.assertFalse(_perfect("apoc", "score", "3,849"))
        self.assertTrue(_perfect("apoc", "score", "11,550", total=True))
        self.assertTrue(_perfect("moc", "cycles", "0"))
        self.assertFalse(_perfect("aa", "cycles", "2"))


def _stage(level, group, elite, *waves):
    """A made-up Hakushin stage: its level, HP curve, elite group and waves of monster ids."""
    return {"level": level, "hard_level_group": group, "elite_group": elite,
            "monster_list": [{f"monster{i}": m for i, m in enumerate(w)} for w in waves]}


def _value(hp_base, *children, bars=None, phases=None):
    """A made-up monstervalue.json entry: (variant id, HPModifyRatio, its own EliteGroup) per variant."""
    out = {"HPBase": hp_base, "child": [{"Id": c, "HPModifyRatio": r, "EliteGroup": e} for c, r, e in children]}
    if bars:
        out["MaxMonsterPhase"] = bars
    if phases:
        out["PhaseList"] = [{"PhaseNum": i + 1, "PhaseMaxHPRatio": r} for i, r in enumerate(phases)]
    return out


class HsrEnemiesTest(unittest.TestCase):
    """HP worked out as hsr.nanoka.cc does it. The tables are made up in Hakushin's shapes, with the real rows the
    worked examples use (each matched against the site's own numbers)."""

    @classmethod
    def setUpClass(cls):
        from bot.hsr_enemies import Tables
        cls.TABLES = Tables(
            [{"HardLevelGroup": 1, "Level": 90, "HPRatio": 236.534716}, {"HardLevelGroup": 3, "Level": 95, "HPRatio": 375.438496},
             {"HardLevelGroup": 1, "Level": 85, "HPRatio": 188.263594},
             {"HardLevelGroup": 3, "Level": 120, "HPRatio": {"Value": 1938.763448}}],  # the raw files' {"Value": x} too
            [{"EliteGroup": 173, "HPRatio": 9.6}, {"EliteGroup": 164, "HPRatio": 6.5}, {"EliteGroup": 169, "HPRatio": 8},
             {"EliteGroup": 57, "HPRatio": 1}, {"EliteGroup": 2, "HPRatio": 1.7}],
            [{"EliteGroup": 349, "HPRatio": 8}],  # InfiniteEliteGroup.json: Anomaly Arbitration's wave groups
            {"3024013": _value(5812.5, (302401304, 1, 1), bars=2),
             "3024012": _value(5812.5, (302401204, 1, 1)),
             "4034014": _value(7672.5, (4034014, 1, 1)),
             "8015030": dict(_value(14880, (8015030, 1, 1), (801503006, 0.375, 1), bars=3),  # as Hakushin writes it now
                             PhaseList=[{"phase_num": i + 1, "phase_max_hp_ratio": r} for i, r in enumerate((1.0, 1.0, 1.9))]),
             "5034010": _value(2092.5, (5034010, 1, 2), bars=2),
             "2034010": _value(2557.5, (2034010, 1, 1), bars=2, phases=[1, 1.5])})
        cls.NAMES = {"3024013": {"en": "Silver Knight", "icon": "SpriteOutput/MonsterFigure/Monster_3024010.png"},
                     "8015030": {"en": "Lord of <i>Ash</i>", "icon": "SpriteOutput/MonsterFigure/Monster_8015030.png"},
                     "2034010": {"en": "Warhead"}, "5034010": {"en": "Yabuli"}}

    def test_hp_as_the_site_works_it_out(self):
        hp = lambda *a: self.TABLES.hp(*a)["hp"]  # noqa: E731
        # Silver Knight, Apocalyptic Shadow 3022 Starward: 5812.5 x 1 x 9.6 x 236.534716 = 13,198,637 (site: same)
        self.assertEqual(hp(302401304, _stage(90, 1, 173)), 13198637)
        self.assertEqual(self.TABLES.hp(302401304, _stage(90, 1, 173))["bars"], 2)  # the site: "x 2"
        # Flame Reaver, Pure Fiction 2027 floor 4: 7672.5 x 1 x 1 x 188.263594 x (1 + 45) = 66,444,812 (site: same)
        self.assertEqual(hp(4034014, _stage(85, 1, None), {"elite_group": 57, "param_list": [0.12, 45]}), 66444812)
        # Yabuli, Anomaly Arbitration 11 Knight I: 2092.5 x 1 x InfiniteEliteGroup[349] 8 x 375.438496 = 6,284,840
        self.assertEqual(hp(5034010, _stage(95, 3, None), {"elite_group": 349, "param_list": []}), 6284840)
        # Asat Pramad on Plight: 14880 x 0.375 x 8 x 1938.763448 = 86,546,400 (site: same)
        self.assertEqual(hp(801503006, _stage(120, 3, None), {"elite_group": 169}), 86546400)

    def test_the_sites_fallbacks(self):
        hp = lambda *a: self.TABLES.hp(*a)["hp"]  # noqa: E731
        # an elite group in neither table: the variant's own group (Yabuli's is 2, x1.7), then x1
        self.assertEqual(hp(5034010, _stage(95, 3, 999)), round(2092.5 * 1.7 * 375.438496))
        self.assertEqual(hp(2034010, _stage(95, 3, 999)), round(2557.5 * 375.438496))
        self.assertIsNone(self.TABLES.hp(1234567, _stage(95, 3, 1)))  # not in monstervalue.json
        self.assertEqual(hp(302401299, _stage(90, 1, 173)), 13198637)  # a variant not listed: the monster's own
        self.assertEqual(hp(5034010, _stage(95, 3, None), {"elite_group": 349, "param_list": [0, 3]}), round(2092.5 * 8 * 375.438496 * 4))
        # InfiniteEliteGroup is only for waves
        self.assertEqual(hp(5034010, _stage(95, 3, 349)), round(2092.5 * 1.7 * 375.438496))

    def test_memory_of_chaos_floor_by_id_or_number(self):
        from bot.hsr_enemies import floor_enemies
        season = [{"id": 5511, "event_id_list1": [_stage(92, 3, 164, [2034010])], "event_id_list2": [_stage(92, 3, 164, [2034010])]},
                  {"id": 5512, "event_id_list1": [_stage(95, 3, 164, [8012030, 2034010, 8012030], [2034010, 2034010])],
                   "event_id_list2": [_stage(95, 3, 164, [302401304])]},
                  {"id": 5513, "event_id_list": [_stage(90, 1, 173, [8012030], [302401304])]}]
        found = floor_enemies("moc", season, self.NAMES, self.TABLES, "5512")
        self.assertEqual(found.keys(), {"1", "2", "3"})
        self.assertEqual([(e["name"], e["level"]) for e in found["1"]], [("Warhead", 95)])  # the last wave, each kind once
        self.assertEqual(found["1"][0]["hp"], round(2557.5 * 375.438496 * 6.5))
        self.assertEqual((found["1"][0]["bars"], found["1"][0]["phases"]), (2, [1, 1.5]))  # bars of different size
        self.assertIsNone(found["1"][0]["art"])
        self.assertEqual((found["3"][0]["hp"], found["3"][0]["phases"]), (13198637, []))
        self.assertTrue(found["3"][0]["art"].endswith("/assets/hsr/monsterfigure/Monster_3024010.webp"))
        by_number = floor_enemies("moc", season, self.NAMES, self.TABLES, "9999", 2)  # an unknown id: the 2nd floor
        self.assertEqual(by_number["2"], found["2"])
        self.assertEqual(floor_enemies("moc", season, self.NAMES, self.TABLES, "9999").keys(), {"3"})

    def test_pure_fiction_takes_the_last_waves_elite_group_and_hp_bonus(self):
        from bot.hsr_enemies import floor_enemies
        ability = "FantasticStory_Wave_Ability_0001"
        stage = _stage(85, 1, None, [8012030], [8012030], [4034014])
        waves = {"2": {"elite_group": 57, "ability": ability, "param_list": [0.05, 9]},
                 "1": {"elite_group": 57, "ability": ability, "param_list": [0, 4]},
                 "3": {"elite_group": 57, "ability": ability, "param_list": [0.12, 45]}}
        season = {"level": [{"id": 20274, "event_id_list1": [stage], "infinite_list1": waves}]}
        self.assertEqual(floor_enemies("pf", season, self.NAMES, self.TABLES, "20274")["1"][0]["hp"], 66444812)

    def test_pure_fiction_starward_tags_the_boss_when_only_adds_are_corroded(self):
        """Pure Fiction 2028 Starward: the invasion lists only the adds, never the boss. Only the boss is shown, with
        the corrosion level (for the "VORACITY LV 3" tag) and no params (so no extra-HP lines)."""
        from bot.hsr_enemies import floor_enemies
        invasion = {"level": 3, "monster_param": [0.6, 0.8, 1, 3, 1.44], "monster_list": [{"monster_id": 8012040}]}
        stage = dict(_stage(85, 1, None, [5012010], [402301002], [4034014]), invasion=invasion)
        waves = {"1": {"elite_group": 57, "param_list": [0, 6]}, "2": {"elite_group": 57, "param_list": [0.05, 12]},
                 "3": {"elite_group": 57, "param_list": [0.12, 45]}}
        season = {"level": [{"id": 20285, "event_id_list": [stage], "infinite_list": waves}]}
        found = floor_enemies("pf", season, self.NAMES, self.TABLES, "", 4)["3"]
        self.assertEqual([e["id"] for e in found], [4034014])
        self.assertEqual(found[0]["corrosion"], 3)
        self.assertNotIn("voracity", found[0])

    def test_anomaly_arbitration_knights_and_the_king(self):
        from bot.hsr_enemies import floor_enemies
        from bot.records_hsr import _hp
        season = {"pre_level": [{"id": 1101, "event_id_list": [_stage(95, 3, None, [5034010])],
                                 "infinite_list": {"1": {"elite_group": 349, "param_list": []}}}],
                  "boss_level": {"id": 1104, "event_id_list": [_stage(100, 3, None, [801503006])]},
                  "boss_config": {"event_id_list": [_stage(120, 3, None, [801503006])], "infinite_list": {"9": {"elite_group": 169}}}}
        found = floor_enemies("aa", season, self.NAMES, self.TABLES)
        self.assertEqual(found["1101"], found["K1"])
        self.assertEqual(found["K1"][0]["hp"], 6284840)
        self.assertEqual((found["PLIGHT"][0]["hp"], found["PLIGHT"][0]["bars"]), (86546400, 3))
        self.assertEqual(found["PLIGHT"][0]["phases"], [1, 1, 1.9])  # the site: P1 86,546,400 / P2 86,546,400 / P3 164,438,160
        self.assertEqual(_hp(R.Enemy("a", hp=86546400, bars=3, phases=[1, 1, 1.9])), "86,546,400 / 86,546,400 / 164,438,160")
        self.assertEqual(found["PLIGHT"][0]["name"], "Lord of Ash")  # markup dropped
        rec = R.hsr_aa(F.aa())
        rec.teams[3].key = "1104:plight|PLIGHT"
        R.set_enemies(rec, {"K2": found["K1"], "PLIGHT": found["PLIGHT"]})
        self.assertEqual((rec.teams[1].enemies[0].name, rec.teams[1].enemies[0].level), ("Yabuli", 95))  # by place
        self.assertEqual((rec.teams[3].enemies[0].hp, rec.teams[3].enemies[0].bars), (86546400, 3))
        self.assertEqual(rec.teams[0].enemies[0].name, "Wolf Knight")  # not found: HoYoLAB's stays

    def test_hp_written_like_the_site(self):
        from bot.records_hsr import _hp
        self.assertEqual(_hp(R.Enemy("a", hp=6241196)), "6,241,196")
        self.assertEqual(_hp(R.Enemy("a", hp=6241196, bars=2)), "6,241,196 ×2")
        self.assertEqual(_hp(R.Enemy("a", hp=1000, bars=2, phases=[1, 1.5])), "1,000 / 1,500")

    def test_floor_numbers(self):
        from bot.hsr_enemies import base_id, floor_number
        self.assertEqual([floor_number(n) for n in ("Survival of the Fittest (XII)Starward Mode", "Pure Fiction (4)", "04", "(IX)")],
                         [12, 4, 4, 9])
        self.assertEqual((base_id(501402404), base_id(5014024)), (5014024, 5014024))

    def test_readers_note_the_floor_to_look_up(self):
        data = F.moc()
        data.season, data.floors[0].id = 1036, 5512
        rec = R.hsr_moc(data)
        self.assertEqual((rec.season_id, rec.floor_id, rec.floor_no), ("1036", "5512", 12))
        self.assertEqual([t.key for t in rec.teams], ["1", "2", "3"])
        self.assertEqual([t.label for t in rec.teams], ["Node 1", "Node 2", "Starward"])
        R.set_enemies(rec, {"1": [{"name": "Warhead", "art": "a", "level": 95, "hp": 6241196}]})
        self.assertEqual(rec.teams[0].enemies, [R.Enemy("Warhead", "a", 95, 6241196)])
        self.assertEqual(rec.teams[1].enemies, [])

    def test_apocalyptic_shadow_starts_with_hoyolabs_bosses(self):
        from types import SimpleNamespace as NS
        data = F.apoc()
        data.seasons[0].id, data.seasons[0].upper_boss = 3022, NS(name="The Conductor", icon="boss.png")
        rec = R.hsr_apoc(data)
        self.assertEqual(rec.teams[0].enemies, [R.Enemy("The Conductor", "boss.png")])
        self.assertEqual((rec.season_id, rec.floor_no), ("3022", 4))

    def test_hp_change_since_the_enemy_last_came(self):
        from bot.hsr_enemies import add_changes, hp_change
        now = {"1": [{"id": 302401304, "name": "Silver Knight", "hp": 1125, "bars": 2, "phases": []}],
               "2": [{"id": 4034014, "name": "Flame Reaver", "hp": 920, "bars": 1, "phases": []}],
               "3": [{"id": 8015030, "name": "Lord of Ash", "hp": 500, "bars": 1, "phases": []}]}
        history = [("3021", "Newer", {"floor": [{"id": 9999999, "name": "Someone Else", "hp": 1}]}),
                   ("3020", "Older", {"floor": [{"id": 302401399, "name": "Silver Knight", "hp": 1000, "bars": 2},  # same monster
                                                {"id": 1234567, "name": "Flame Reaver", "hp": 1000, "bars": 1}]}),  # same name
                   ("3015", "Oldest", {"floor": [{"id": 302401304, "name": "Silver Knight", "hp": 10, "bars": 2}],
                                       "starward": [{"id": 4034014, "name": "Flame Reaver", "hp": 1, "bars": 1}]})]
        add_changes("apoc", now, history)
        knight, reaver, lord = now["1"][0], now["2"][0], now["3"][0]
        self.assertEqual((knight["change"], knight["prev_season"], knight["prev_season_id"]), (12.5, "Older", "3020"))  # the latest
        self.assertEqual((reaver["change"], reaver["prev_season"]), (-8.0, "Older"))  # a drop
        self.assertNotIn("change", lord)  # starward only: never on a floor before
        self.assertIsNone(R.Enemy("x").change)
        # bars changed: all of them compared; unchanged: 0
        self.assertEqual(hp_change({"hp": 100, "bars": 3}, {"hp": 150, "bars": 2}), 0)
        self.assertEqual(hp_change({"hp": 100, "bars": 2, "phases": [1, 1.5]}, {"hp": 100, "bars": 1}), 150)
        self.assertIsNone(hp_change({"hp": 100}, {"hp": 0}))
        # Anomaly Arbitration: by place, any knight
        aa = {"K2": [{"id": 5034010, "name": "Yabuli", "hp": 110, "bars": 2}], "KING": [{"id": 8015030, "hp": 5}]}
        add_changes("aa", aa, [("9", "Past", {"knight": [{"id": 5034010, "name": "Yabuli", "hp": 100, "bars": 2}],
                                              "plight": [{"id": 8015030, "hp": 1}]})])
        self.assertAlmostEqual(aa["K2"][0]["change"], 10)
        self.assertNotIn("change", aa["KING"][0])  # the King isn't the King on Plight
        rec = R.hsr_aa(F.aa())
        R.set_enemies(rec, aa)
        self.assertEqual((rec.teams[1].enemies[0].change, rec.teams[1].enemies[0].prev_season), (10.0, "Past"))

    def test_voracity_corrosion(self):
        from bot.hsr_enemies import floor_enemies, voracity, voracity_extra
        from bot.records_hsr import CHANGE_H, _foes_h, FOE_H, VOR_H, _voracity
        lv2, lv3, lv4 = [0.4, 0.4, 1, 1, 0.72], [0.6, 0.8, 1, 3, 1.44], [0.77, 1.2, 1, 3, 1.8]  # monster_param
        invasion = {"level": 3, "maze_buff_param": [0.65, 0.3, 0.5, 1, 0.5], "monster_param": lv3,
                    "monster_list": [{"monster_id": 302401304, "param_list": []}, {"monster_id": 4062010, "param_list": [1, 0]}]}
        stage = dict(_stage(90, 1, 173, [302401304, 2034010]), invasion=invasion)
        self.assertEqual(voracity(302401304, stage), {"voracity": lv3, "corrosion": 3})  # monster_param, not the maze buff's
        self.assertEqual(voracity(2034010, stage), {})  # in the stage, but not corroded
        self.assertEqual(voracity(302401304, _stage(90, 1, 173)), {})  # no corrosion on the stage
        found = floor_enemies("moc", [{"id": 5513, "event_id_list": [stage]}], self.NAMES, self.TABLES)["3"]
        knight, warhead = found
        self.assertEqual((knight["hp"], knight["voracity"], knight["corrosion"]), (13198637, lv3, 3))  # HP as it was
        self.assertNotIn("voracity", warhead)
        # HealR x s_n / CR of the last bar's HP (Elation DMG, any other DMG): the community table for several bars
        for level, params, multi, single in ((2, lv2, (0.36, 0.36), (0.2, 0.2)), (3, lv3, (0.36, 1.08), (0.2, 0.6)),
                                             (4, lv4, (0.5625, 1.575), (0.375, 1.05))):
            with self.subTest(level=level):
                self.assertEqual(voracity_extra(1000000, 2, [], params, level), [(round(1e6 * s), s) for s in multi])
                self.assertEqual(voracity_extra(1000000, 1, [], params, level), [(round(1e6 * s), s) for s in single])
        self.assertEqual(voracity_extra(7258991, 2, [], lv3, 3), [(2613237, 0.36), (7839710, 1.08)])  # Judge of Oblivion
        plight = R.Enemy("a", hp=86546400, bars=3, phases=[1, 1, 1.9], voracity=lv4, corrosion=4)  # last bar 164,438,160
        self.assertEqual(_voracity(plight), ["+92,496,465 (56.25%)", "+258,990,102 (157.5%)"])
        self.assertEqual(_voracity(R.Enemy("a", hp=1000000, bars=2, voracity=lv2, corrosion=2)),
                         ["+360,000 (36%)", "+360,000 (36%)"])  # Lv 2: the same, still both lines
        self.assertEqual(_voracity(R.Enemy("a", hp=1000000, voracity=lv3, corrosion=3)),
                         ["+200,000 (20%)", "+600,000 (60%)"])  # one bar
        # Lv 1 and 2 have no Elation branch: p[2] for both
        self.assertEqual(voracity_extra(1000000, 2, [], [0.4, 0.4, 1, 3, 0.72], 2), [(360000, 0.36), (360000, 0.36)])
        self.assertEqual(_voracity(R.Enemy("a", hp=1000000)), [])
        rec = R.hsr_moc(F.moc())
        R.set_enemies(rec, {"1": found})
        self.assertEqual((rec.teams[0].enemies[0].voracity, rec.teams[0].enemies[0].corrosion), (lv3, 3))
        self.assertEqual(_foes_h(rec), FOE_H + 2 * VOR_H)  # two lines: other DMG and Elation
        rec.teams[1].enemies = [R.Enemy("b", hp=1, change=5.0)]  # the tallest stack sets the row: no slot is shared
        self.assertEqual(_foes_h(rec), FOE_H + 2 * VOR_H)
        rec.teams[0].enemies[0].change = 1.0
        self.assertEqual(_foes_h(rec), FOE_H + 2 * VOR_H + CHANGE_H)

    def test_every_wave_of_memory_of_chaos(self):
        """Each wave in order, each kind once with how many stand there, ranks from monster.json, the stage's HP."""
        from bot.hsr_enemies import floor_waves
        names = dict(self.NAMES, **{"2034010": {"en": "Warhead", "rank": "LittleBoss", "icon": "SpriteOutput/MonsterFigure/Monster_2034010.png"},
                                    "3024013": {"en": "Silver Knight", "rank": "Elite", "icon": "SpriteOutput/MonsterFigure/Monster_3024010.png"}})
        stage = _stage(95, 3, 164, [302401304, 2034010, 302401304], [2034010])
        waves = floor_waves("moc", [{"id": 5512, "event_id_list1": [stage]}], names, self.TABLES, "5512")["1"]
        self.assertEqual([[(e["name"], e["rank"], e["count"]) for e in w["enemies"]] for w in waves],
                         [[("Silver Knight", "elite", 2), ("Warhead", "boss", 1)], [("Warhead", "boss", 1)]])
        self.assertEqual(waves[1]["enemies"][0]["hp"], round(2557.5 * 375.438496 * 6.5))  # as on the boss panel
        self.assertEqual(waves[0]["enemies"][0]["icon"], "https://static.nanoka.cc/assets/hsr/monstermiddleicon/Monster_3024010.webp")
        self.assertFalse(waves[0]["endless"])

    def test_pure_fiction_waves_with_their_adds(self):
        """Pure Fiction 2028 Starward's shape: each wave's lineup, then the adds its infinite_list wave sends in, HP
        with that wave's elite group and bonus; the corroded adds carry Voracity; the unseen spawner is left out."""
        from bot.hsr_enemies import floor_enemies, floor_waves
        names = dict(self.NAMES, **{"8003060": {"en": "Fictional Ensemble", "rank": "Elite",
                                                "icon": "SpriteOutput/BattleEventIcon/Monster_Unknown.png"},
                                    "4034014": {"en": "Flame Reaver", "rank": "LittleBoss", "icon": "SpriteOutput/MonsterFigure/Monster_4034010.png"},
                                    "2034010": {"en": "Warhead", "rank": "MinionLv2", "icon": "SpriteOutput/MonsterFigure/Monster_2034010.png"}})
        invasion = {"level": 3, "monster_param": [0.6, 0.8, 1, 3, 1.44], "monster_list": [{"monster_id": 2034010}]}
        stage = dict(_stage(85, 1, None, [5034010, 5034010], [4034014]), invasion=invasion)
        waves = {"1": {"elite_group": 57, "param_list": [0, 4], "monster_group_id_list": [8003060, 5034010, 5034010, 2034010, 5034010]},
                 "2": {"elite_group": 57, "param_list": [0.12, 45], "monster_group_id_list": [4034014]}}
        season = {"level": [{"id": 20285, "event_id_list": [stage], "infinite_list": waves}]}
        found = floor_waves("pf", season, names, self.TABLES, "", 4)["3"]
        first, last = found
        self.assertEqual([(e["name"], e["count"]) for e in first["enemies"]], [("Yabuli", 2), ("Warhead", 0)])
        self.assertTrue(first["endless"])  # more come in than stand at the start
        self.assertFalse(last["endless"])
        self.assertEqual(first["enemies"][1]["hp"], round(2557.5 * 188.263594 * 5))  # wave 1: x (1 + 4)
        self.assertEqual((first["enemies"][1]["corrosion"], first["enemies"][1]["voracity"]), (3, [0.6, 0.8, 1, 3, 1.44]))
        self.assertNotIn("corrosion", first["enemies"][0])
        self.assertEqual(last["enemies"][0]["hp"], 66444812)  # the same as the boss panel
        boss = floor_enemies("pf", season, names, self.TABLES, "", 4)["3"][0]
        self.assertEqual((boss["hp"], boss["corrosion"]), (66444812, 3))  # its panel's tag (PR #108) as it was
        self.assertNotIn("voracity", boss)

    def test_summons_from_the_voracity_list(self):
        """Apocalyptic Shadow lists only the boss in its waves; the corroded summons it lists join the last wave."""
        from bot.hsr_enemies import stage_waves
        invasion = {"level": 3, "monster_param": [0.6, 0.8, 1, 3, 1.44],
                    "monster_list": [{"monster_id": 2034010}, {"monster_id": 302401304}]}
        stage = dict(_stage(90, 1, 173, [302401304]), invasion=invasion)
        waves = stage_waves(stage, [], self.NAMES, self.TABLES)
        self.assertEqual([(e["name"], e["summon"], e["count"], bool(e.get("corrosion"))) for e in waves[0]["enemies"]],
                         [("Silver Knight", False, 1, True), ("Warhead", True, 0, True)])

    def test_waves_reach_the_teams(self):
        rec = R.hsr_aa(F.aa())
        rec.teams[3].key = "1104:plight|PLIGHT"
        wave = {"enemies": [{"name": "Yabuli", "rank": "boss", "icon": "y.webp", "count": 2, "level": 95, "hp": 10,
                             "voracity": [1, 2, 3, 4, 5], "corrosion": 4, "summon": True}], "endless": True}
        R.set_enemies(rec, {"_waves": {"K2": [wave], "PLIGHT": [wave, wave]}})
        self.assertEqual(rec.teams[1].waves, [R.Wave([R.Enemy("Yabuli", None, 95, 10, voracity=[1, 2, 3, 4, 5], corrosion=4,
                                                              rank="boss", icon="y.webp", count=2, summon=True)], True)])
        self.assertEqual(len(rec.teams[3].waves), 2)
        self.assertEqual(rec.teams[0].waves, [])
        # the boss's HP change moves into its wave row; the wave screen takes the boss panels' place, at least WAVES_MIN
        from bot.records_hsr import WAVES_MIN, _foes_h, _waves_h
        boss = {"name": "Yabuli", "art": "a", "level": 95, "hp": 10, "change": 7.5, "prev_season": "Before"}
        R.set_enemies(rec, {"K3": [boss], "_waves": {"K3": [wave]}})
        self.assertEqual((rec.teams[2].waves[0].enemies[0].change, rec.teams[2].waves[0].enemies[0].prev_season), (7.5, "Before"))
        self.assertEqual(_waves_h(rec), WAVES_MIN)
        self.assertGreater(_foes_h(rec), 0)
        self.assertEqual(_waves_h(R.hsr_aa(F.aa())), 0)  # no waves known: the boss panels as before
        self.assertEqual(rec.teams[1].enemies, R.hsr_aa(F.aa()).teams[1].enemies)  # HoYoLAB's boss stays

    def test_enemies_kept_with_their_waves(self):
        """The waves are found with the enemies and kept in the same file; one with an HP missing is asked for again."""
        import asyncio
        import tempfile
        from pathlib import Path
        from unittest import mock
        from bot import hsr_enemies as E
        season = {"level": [{"id": 20274, "event_id_list1": [_stage(85, 1, None, [4034014], [4034014])],
                             "infinite_list1": {"1": {"elite_group": 57, "param_list": [0, 4], "monster_group_id_list": [2034010]},
                                                "2": {"elite_group": 57, "param_list": [0.12, 45]}}}]}
        files = {"manifest.json": {"hsr": {"latest": "9.9"}}, "hsr/9.9/en/story/2028.json": season,
                 "hsr/9.9/maze_extra.json": {}, "hsr/9.9/monster.json": self.NAMES}
        game = _game_tables()

        class Resp:
            def __init__(self, data): self.data, self.status = data, 200 if data is not None else 404
            async def __aenter__(self): return self
            async def __aexit__(self, *a): return False
            async def json(self, content_type=None): return self.data
            async def read(self): return json.dumps(self.data).encode()

        class Session:
            def get(self, url):
                if url.startswith(E.GAME_DATA):
                    return Resp(game.get(url[len(E.GAME_DATA) + 1:]))
                return Resp(files.get(url.split("static.nanoka.cc/", 1)[-1]))

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(E, "Tables", lambda *a: self.TABLES):
            found = asyncio.run(E.HsrEnemies(tmp).enemies(Session(), "pf", "2028", "20274"))
            self.assertEqual([[e["id"] for e in w["enemies"]] for w in found["_waves"]["1"]], [[4034014, 2034010], [4034014]])
            self.assertEqual(asyncio.run(E.HsrEnemies(tmp).enemies(Session(), "pf", "2028", "20274")), found)  # kept
            self.assertIn('"version": %d' % E.CACHE_VERSION, (Path(tmp) / "hsr_enemies.json").read_text())

    def test_earlier_seasons_newest_first(self):
        from bot.hsr_enemies import earlier_seasons, season_slots
        index = {"1035": {"en": "Last (1.0)"}, "1036": {"en": "Now"}, "1034": {"en": None}, "120": {"en": "Old mode"},
                 "1037": {"en": "Next"}}
        self.assertEqual(earlier_seasons(index, "1036", ({"1034": {"en": "Before"}},)),
                         [("1035", "Last"), ("1034", "Before")])
        self.assertEqual(earlier_seasons({"9": {"en": "Nine"}, "10": {"en": "Ten"}, "11": {}}, 11), [("10", "Ten"), ("9", "Nine")])
        self.assertEqual(earlier_seasons(index, "now"), [])
        season = [{"id": 5511, "event_id_list1": [_stage(92, 3, 164, [2034010])], "event_id_list2": [_stage(92, 3, 164, [5034010])]},
                  {"id": 5513, "event_id_list": [_stage(90, 1, 173, [302401304])]}]
        slots = season_slots("moc", season, self.NAMES, self.TABLES, 1)
        self.assertEqual([e["name"] for e in slots["floor"]], ["Warhead", "Yabuli"])
        self.assertEqual([e["name"] for e in slots["starward"]], ["Silver Knight"])
        self.assertEqual(season_slots("moc", season, self.NAMES, self.TABLES, 2).keys(), {"starward"})  # no 2nd floor then

    def test_hp_change_written_and_coloured(self):
        from bot import card, card_hsr
        from bot.records_hsr import DIM, DOWN, UP, _change
        card.FONTS = card.FONTS or card.Fonts()
        f = card_hsr._raj("Bold", 14)
        self.assertEqual(_change(12.5, f), ("(+12.5%)", UP))
        self.assertEqual(_change(-8, f)[1], DOWN)
        self.assertIn(_change(-8, f)[0], ("(−8.0%)", "(-8.0%)"))
        self.assertEqual(_change(0.04, f), ("(±0%)", DIM))
        self.assertEqual(_change(1234.5, f)[0], "(+1,234.5%)")

    def test_the_version_of_the_season_an_enemy_last_came_in(self):
        from bot.hsr_enemies import VERSIONS, add_changes, game_version, season_version
        self.assertEqual(game_version("2026-07-20 04:00:00"), "4.4")
        self.assertEqual(game_version("2023-04-26"), "1.0")
        self.assertEqual(game_version("2023-04-25"), "")  # before 1.0
        self.assertEqual(game_version("2099-01-01"), "")  # past the last version listed
        self.assertEqual(game_version(""), "")
        self.assertEqual(season_version("moc", "1030", {"begin": "2026-08-10 04:00:00"}), "4.4")
        self.assertEqual(season_version("pf", "2020", {}), "")  # no date: not known
        self.assertEqual(season_version("aa", "8", {"en": "Enwreathed by the World"}), "4.4")  # one a version from 3.6
        self.assertEqual(season_version("aa", "1", {}), "3.6")
        self.assertEqual(season_version("aa", str(len(VERSIONS) + 1), {}), "")
        self.assertEqual(season_version("aa", "x", {}), "")
        aa = {"K3": [{"id": 5034010, "name": "Illwish Archlotus", "hp": 110, "bars": 2}],
              "K2": [{"id": 1, "name": "Ape", "hp": 10, "bars": 1}]}
        add_changes("aa", aa, [("8", "Enwreathed by the World", {"knight": [{"id": 5034010, "hp": 100, "bars": 2}]}),
                               ("7", "Seven", {"knight": [{"id": 1, "hp": 10, "bars": 1}]})], {"8": "4.4"})
        self.assertEqual(aa["K3"][0]["prev_version"], "4.4")
        self.assertEqual(aa["K2"][0]["prev_version"], "")  # not known: left out
        rec = R.hsr_aa(F.aa())
        R.set_enemies(rec, aa)
        self.assertEqual(rec.teams[2].enemies[0].prev_version, "4.4")

    def test_vs_line_cuts_the_name_before_the_version(self):
        from PIL import ImageDraw
        from bot import card, card_hsr
        from bot.records_hsr import _vs_label
        card.FONTS = card.FONTS or card.Fonts()
        f = card_hsr._raj("SemiBold", 12)
        d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        foe = R.Enemy("Illwish Archlotus", change=137.5, prev_season="Enwreathed by the World", prev_version="4.4")
        self.assertEqual(_vs_label(d, foe, f, 500), "vs Enwreathed by the World · V4.4")
        cut = _vs_label(d, foe, f, d.textlength("vs Enwreathed · V4.4", font=f))
        self.assertTrue(cut.startswith("vs Enwr") and cut.endswith("… · V4.4"), cut)
        self.assertEqual(_vs_label(d, foe, f, d.textlength("vs V4.4", font=f) + 2), "vs V4.4")
        self.assertEqual(_vs_label(d, foe, f, 5), "")
        foe.prev_version = ""
        self.assertEqual(_vs_label(d, foe, f, 500), "vs Enwreathed by the World")  # no version when it isn't known


def _skull_files():
    """The game's files for Anomaly Arbitration's King in "Glee and Gloom" (Divine Skull of Indulgence, 503501202), cut
    down to what is read, in their shapes (the scrambled keys as the files have them)."""
    dyn = lambda h: {"IsDynamic": True, "PostfixExpr": {"OpCodes": "AQAR", "FixedValues": [], "DynamicHashes": [h]}}  # noqa: E731
    read = lambda key, i: {"ReadInfo": {"Type": "SkillParam", "TriggerKey": key, "Index": i}}  # noqa: E731
    return {
        "ExcelOutput/HardLevelGroup.json": [{"HardLevelGroup": 3, "Level": 100, "HPRatio": {"Value": 500}}],
        "ExcelOutput/EliteGroup.json": [{"EliteGroup": 1, "HPRatio": {"Value": 1}}],
        "ExcelOutput/MonsterConfig.json": [
            {"MonsterID": 503501202, "MonsterTemplateID": 5035012, "SkillList": [503501210, 503501215],
             "HPModifyRatio": {"Value": 0.513889}, "EliteGroup": 1,
             "OverrideSkillParams": [
                 {"BOKJJKFCFME": 503501210, "NFNILIEFKHJ": {"Value": -1}, "ANLGHKHLFDE": {"Value": -1},
                  "PBLPLDJKPEI": [{"Value": -1}, {"Value": 1}, {"Value": -1}, {"Value": -1}, {"Value": 1}]},
                 {"BOKJJKFCFME": 503501215, "NFNILIEFKHJ": {"Value": -1}, "ANLGHKHLFDE": {"Value": -1},
                  "PBLPLDJKPEI": [{"Value": -1}] * 6 + [{"Value": 2.35}]}]},
            {"MonsterID": 3024020, "MonsterTemplateID": 3024020, "SkillList": []}],
        "ExcelOutput/MonsterTemplateConfig.json": [
            {"MonsterTemplateID": 5035012, "HPBase": {"Value": 16740},
             "JsonConfig": "Config/ConfigCharacter/Monster/Monster_W5_Gluttony_02_Config.json"},
            {"MonsterTemplateID": 3024020, "JsonConfig": "Config/ConfigCharacter/Monster/Monster_W3_Sam_00_Config.json"}],
        "ExcelOutput/MonsterSkillConfig.json": [
            {"SkillID": 503501210, "SkillTriggerKey": "PassiveSkill01", "ParamList": [{"Value": v} for v in (0.77, 1.6, 1, 3, 1.6)]},
            {"SkillID": 503501215, "SkillTriggerKey": "PassiveSkill04",
             "ParamList": [{"Value": v} for v in (0.35, 0.35, 0.9, 0.98, 0.85, 200, 2.222222, 1, 160)]}],
        "Config/ConfigCharacter/Monster/Monster_W5_Gluttony_00_Config.json": {
            "MaxMonsterPhase": 2, "PhaseList": [{"PhaseNum": 1}, {"PhaseNum": 2}],
            "AbilityList": ["Monster_Common_MuteHitFly", "Monster_W5_Gluttony_00_Passive01"],
            "DynamicValues": {"Floats": {str(h): read("PassiveSkill01", i) for i, h in
                                         enumerate((861542194, 52792563, -1229906434, 1966258556, -2031751798))}}},
        "Config/ConfigCharacter/Monster/Monster_W5_Gluttony_02_Config.json": {
            "ParentConfigPath": "Config/ConfigCharacter/Monster/Monster_W5_Gluttony_00_Config.json",
            "MaxMonsterPhase": 3, "PhaseList": [{"PhaseNum": 1}, {"PhaseNum": 2}, {"PhaseNum": 3, "PhaseMaxHPRatio": dyn(-1674112957)}],
            "DynamicValues": {"Floats": {"-1674112957": read("PassiveSkill04", 6)}}},
        "Config/ConfigAbility/Monster/Monster_W5_Gluttony_00_Ability.json": {"AbilityList": [
            {"Name": "Monster_W5_Gluttony_00_Passive01", "OnStart": [
                {"$type": "RPG.GameCore.AddModifier", "TargetType": {"$type": "RPG.GameCore.TargetAlias", "Alias": "AllEnemy"},
                 "ModifierName": {"Value": "MCommon_Gluttony_LV1"}, "DynamicValues": {}},  # on others: not its own
                {"$type": "RPG.GameCore.AddModifier", "TargetType": {"$type": "RPG.GameCore.TargetAlias", "Alias": "Caster"},
                 "ModifierName": {"Value": "MCommon_Gluttony_Unique"},
                 "DynamicValues": {f"MDF_Param{i + 1}": dyn(h) for i, h in
                                   enumerate((861542194, 52792563, -1229906434, 1966258556, -2031751798))}}]},
            {"Name": "Monster_W5_Gluttony_00_Unused", "OnStart": []}]},
        "Config/ConfigCharacter/Monster/Monster_W3_Sam_00_Config.json": {"AbilityList": []},
    }


def _excel(files):
    """The game's tables (hsr_gamedata.Excel) from files in their paths."""
    from bot.hsr_gamedata import TABLES, Excel
    return Excel({name: files.get(path) for name, path in TABLES.items()})


def _game_tables(**more):
    """The fewest game tables the lookup takes as had (see hsr_gamedata.REQUIRED), plus more (name: rows)."""
    from bot.hsr_gamedata import TABLES
    rows = {"monsters": [{"MonsterID": 1, "MonsterTemplateID": 1}], "templates": [{"MonsterTemplateID": 1}],
            "skills": [{"SkillID": 1}], "hard": [{"HardLevelGroup": 1, "Level": 1, "HPRatio": {"Value": 1}}],
            "elite": [{"EliteGroup": 1, "HPRatio": {"Value": 1}}]} | more
    return {TABLES[name]: r for name, r in rows.items()}


class HsrGameDataTest(unittest.TestCase):
    """What Hakushin leaves out of a boss, from the game's own files (hsr_gamedata), and the boss of a node."""

    def lookup(self, files, ids):
        import asyncio
        from bot.hsr_gamedata import GameData

        async def get(path):
            return files.get(path)
        return asyncio.run(GameData(_excel(files), get).monsters(ids))

    def test_the_kings_bars_and_own_voracity(self):
        found = self.lookup(_skull_files(), [503501202, 3024020, 1234567])
        self.assertEqual(found[503501202], {"phases": [1.0, 1.0, 2.35], "voracity": [0.77, 1.0, 1.0, 3.0, 1.0],
                                            "corrosion": 4, "innate": True})
        self.assertEqual(found[3024020], {"phases": [1.0]})  # one bar, no Voracity of its own
        self.assertEqual(found[1234567], {})  # not in the files
        self.assertIsNone(self.lookup({}, [503501202]))  # the files not had: asked again later

    def test_shapes(self):
        from bot.hsr_gamedata import ability_file, overrides
        self.assertEqual(ability_file("Monster_W5_Gluttony_00_Passive01"),
                         "Config/ConfigAbility/Monster/Monster_W5_Gluttony_00_Ability.json")
        self.assertIsNone(ability_file("Monster_Common_PassiveSkill_StanceBreak_Action"))
        # the scrambled keys found by their shape, whatever they're called
        self.assertEqual(overrides({"OverrideSkillParams": [{"X": 7, "Y": {"Value": -1}, "Z": [{"Value": -1}, {"Value": 2}]}]}, {7}),
                         {7: [-1.0, 2.0]})

    def test_the_king_on_the_card(self):
        """Glee and Gloom's King: 25,851,235 a bar (16740 x 0.513889 x the wave's elite group x HardLevelGroup 3 Lv 100),
        three bars, the last 2.35 times as big, and its own Voracity worked out as Lv 4."""
        from bot.hsr_enemies import Tables, floor_enemies, floor_waves
        from bot.records_hsr import _hp, _voracity, _vor_label
        tables = Tables([{"HardLevelGroup": 3, "Level": 100, "HPRatio": 500.0}], [],
                        [{"EliteGroup": 369, "HPRatio": 6.0}],
                        {"5035012": _value(16740, (5035012, 1, 1), (503501202, 0.513889, 1))})
        names = {"5035012": {"en": "Divine Skull of Indulgence", "rank": "BigBoss",
                             "icon": "SpriteOutput/MonsterFigure/Monster_5035010.png"}}
        season = {"boss_level": {"id": 1204, "event_id_list": [_stage(100, 3, None, [503501202])],
                                 "infinite_list": {"1": {"elite_group": 369, "param_list": []}}}}
        plain = floor_enemies("aa", season, names, tables)["KING"][0]
        self.assertEqual((plain["bars"], plain["phases"]), (1, []))  # Hakushin alone: one bar
        self.assertNotIn("voracity", plain)
        tables.extra = self.lookup(_skull_files(), [503501202])
        king = floor_enemies("aa", season, names, tables)["KING"][0]
        hp = round(16740 * 0.513889 * 6 * 500)
        self.assertEqual((king["hp"], king["bars"], king["phases"]), (hp, 3, [1.0, 1.0, 2.35]))
        self.assertEqual((king["voracity"], king["corrosion"], king["innate"]), ([0.77, 1.0, 1.0, 3.0, 1.0], 4, True))
        row = floor_waves("aa", season, names, tables)["KING"][0]["enemies"][0]
        self.assertEqual((row["phases"], row["corrosion"], row["innate"]), ([1.0, 1.0, 2.35], 4, True))
        rec = R.hsr_aa(F.aa())
        rec.teams[3].key = "1204|KING"
        R.set_enemies(rec, {"KING": [king], "_waves": {"KING": [{"enemies": [row]}]}})
        foe = rec.teams[3].enemies[0]
        self.assertTrue(foe.innate and rec.teams[3].waves[0].enemies[0].innate)
        self.assertEqual(_vor_label(foe), "VORACITY")
        self.assertEqual(_vor_label(R.Enemy("a", corrosion=3)), "VORACITY LV 3")
        real = R.Enemy("Divine Skull of Indulgence", hp=25851235, bars=3, phases=[1, 1, 2.35],
                       voracity=[0.77, 1, 1, 3, 1], corrosion=4, innate=True)
        self.assertEqual(_hp(real), "25,851,235 / 25,851,235 / 60,750,402")
        # last bar 60,750,402: Elation 1 - 4^-2 = 93.75% suppressed / 3 = 31.25%; other 1 - 2^-3 = 87.5% / 1
        self.assertEqual(_voracity(real), ["+18,984,501 (31.25%)", "+53,156,602 (87.5%)"])

    def test_the_games_bars_come_first(self):
        """Asat Pramad on Plight: 1 / 1.2 / 1.65 in the game's files, 1 / 1 / 1.9 on Hakushin."""
        from bot.hsr_enemies import Tables
        tables = Tables([], [], [], {"8015030": _value(1000, (801503006, 1, 1), bars=3, phases=[1, 1, 1.9])})
        self.assertEqual(tables.hp(801503006, _stage(1, 1, None))["phases"], [1, 1, 1.9])  # the game's not had
        tables.extra = {801503006: {"phases": [1.0, 1.2, 1.65]}}
        self.assertEqual(tables.hp(801503006, _stage(1, 1, None))["phases"], [1.0, 1.2, 1.65])
        tables.extra = {801503006: {}}  # not in the game's files: Hakushin's
        self.assertEqual(tables.hp(801503006, _stage(1, 1, None))["bars"], 3)

    def test_the_boss_of_the_last_wave_comes_first(self):
        """Knight I of Glee and Gloom: the elite "Shell of Faded Rage" stands before Sam in the last wave; Sam is the
        node's boss, first among its enemies and behind its waves."""
        from bot.hsr_enemies import Tables, floor_enemies, shown_ids
        from bot.records_hsr import _boss_first
        names = {"2013010": {"en": "Aurumaton Gatekeeper", "rank": "Elite"},
                 "3013010": {"en": 'Memory Zone Meme "Shell of Faded Rage"', "rank": "Elite"},
                 "3024020": {"en": "Stellaron Hunter: Sam", "rank": "LittleBoss"},
                 "1000": {"en": "Add"}, "1001": {"en": "Add Two"}}
        stage = _stage(95, 3, None, [2013010, 3013010], [3013010, 3024020])
        self.assertEqual(shown_ids(stage, names), [3024020, 3013010])
        self.assertEqual(shown_ids(_stage(95, 3, None, [1000, 3013010, 1001, 2013010]), names), [3013010, 2013010, 1000])
        self.assertEqual(shown_ids(_stage(95, 3, None, [1001, 1000]), names), [1001, 1000])  # no boss or elite: as they stand
        tables = Tables([], [], [], {})
        found = floor_enemies("aa", {"pre_level": [{"id": 1201, "event_id_list": [stage]}]}, names, tables)["K1"]
        self.assertEqual([(e["name"], e["rank"]) for e in found],
                         [("Stellaron Hunter: Sam", "boss"), ('Memory Zone Meme "Shell of Faded Rage"', "elite")])
        foes = [R.Enemy("add"), R.Enemy("elite", rank="elite"), R.Enemy("boss", rank="boss"), R.Enemy("elite 2", rank="elite")]
        self.assertEqual([e.name for e in _boss_first(foes)], ["boss", "elite", "elite 2", "add"])

    def test_bosses_looked_up_once_and_asked_again_without_the_files(self):
        """The floor's bosses are looked up in the game's files; without them the floor isn't kept, so it's asked for
        again (with them it is)."""
        import asyncio
        import tempfile
        from unittest import mock
        from bot import hsr_enemies as E
        tables = E.Tables([{"HardLevelGroup": 3, "Level": 100, "HPRatio": 500.0}], [], [],
                          {"5035012": _value(16740, (503501202, 0.513889, 1))})
        names = {"5035012": {"en": "Divine Skull of Indulgence", "rank": "BigBoss"}}
        season = {"boss_level": {"id": 1204, "event_id_list": [_stage(100, 3, None, [503501202])]}}
        hakushin = {"manifest.json": {"hsr": {"latest": "9.9"}}, "hsr/9.9/en/peak/12.json": season,
                    "hsr/9.9/maze_peak.json": {}, "hsr/9.9/monster.json": names}
        game = _skull_files()
        asked = []

        class Resp:
            def __init__(self, data): self.data, self.status = data, 200 if data is not None else 404
            async def __aenter__(self): return self
            async def __aexit__(self, *a): return False
            async def json(self, content_type=None): return self.data
            async def read(self): return json.dumps(self.data).encode()

        class Session:
            def __init__(self, with_game): self.with_game = with_game

            def get(self, url):
                if url.startswith(E.GAME_DATA):
                    asked.append(url)
                    return Resp(game.get(url[len(E.GAME_DATA) + 1:]) if self.with_game else None)
                return Resp(hakushin.get(url.split("static.nanoka.cc/", 1)[-1]))

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(E, "Tables", lambda *a: tables):
            lookup = E.HsrEnemies(tmp)
            found = asyncio.run(lookup.enemies(Session(False), "aa", "12"))
            self.assertEqual(found["KING"][0]["bars"], 1)  # Hakushin's alone for now
            self.assertNotIn("aa/12", lookup.known)  # not kept: asked again
            lookup.missed.clear()
            found = asyncio.run(lookup.enemies(Session(True), "aa", "12"))
            self.assertEqual((found["KING"][0]["bars"], found["KING"][0]["innate"]), (3, True))
            self.assertIn("aa/12", lookup.known)
            n = len(asked)
            self.assertEqual(asyncio.run(E.HsrEnemies(tmp).enemies(Session(True), "aa", "12")), found)  # kept on disk
            self.assertEqual(len(asked), n)


class HsrGameFilesFirstTest(unittest.TestCase):
    """The game's own files are where HP, bars and Voracity come from first; Hakushin's fill what they lack."""

    def tables(self, **game):
        from bot.hsr_enemies import Tables
        tables = Tables([{"HardLevelGroup": 3, "Level": 95, "HPRatio": 375.438496}], [{"EliteGroup": 167, "HPRatio": 7.4}],
                        [{"EliteGroup": 369, "HPRatio": 6.0}],
                        {"4014020": _value(5580, (4014020, 1, 1)), "9000001": _value(100, (9000001, 1, 1))})
        tables.game = _excel(_game_tables(
            monsters=[{"MonsterID": 4014020, "MonsterTemplateID": 4014020, "HPModifyRatio": {"Value": 1}, "EliteGroup": 1},
                      {"MonsterID": 401402001, "MonsterTemplateID": 4014020, "HPModifyRatio": {"Value": 2}, "EliteGroup": 1}],
            templates=[{"MonsterTemplateID": 4014020, "HPBase": {"Value": 5580}}],
            hard=[{"HardLevelGroup": 3, "Level": 95, "HPRatio": {"Value": 375.4385}},
                  {"HardLevelGroup": 3, "Level": 96, "HPRatio": {"Value": 400}}],
            elite=[{"EliteGroup": 167, "HPRatio": {"Value": 7.4}}, {"EliteGroup": 168, "HPRatio": {"Value": 2}}],
            **game))
        return tables

    def test_hp_from_the_games_tables_in_hakushins_digits(self):
        """MoC XII's Giver: 5580 x 7.4 x 375.438496 = 15,502,606 (the game's 375.4385 would make it ...607)."""
        from bot.hsr_enemies import finer
        tables = self.tables()
        self.assertEqual(tables.hp(4014020, _stage(95, 3, 167))["hp"], 15502606)
        self.assertEqual(finer(375.4385, 375.438496), 375.438496)
        self.assertEqual(finer(400.0, 375.438496), 400.0)  # not the same number: the game's
        self.assertEqual((finer(None, 2.0), finer(2.0, None)), (2.0, 2.0))
        # what only the game's files have: a variant, a level, an elite group
        self.assertEqual(tables.hp(401402001, _stage(96, 3, 168))["hp"], 5580 * 2 * 2 * 400)
        # an enemy they don't have: Hakushin's alone
        self.assertEqual(tables.hp(9000001, _stage(95, 3, 167))["hp"], round(100 * 7.4 * 375.438496))
        self.assertIsNone(tables.hp(9999999, _stage(95, 3, 167)))

    def test_waves_from_the_games_files(self):
        """A wave's HP bonus and elite group are the game's (StageInfiniteWaveConfig, StageInfiniteMonsterGroup)."""
        tables = self.tables(
            waves=[{"InfiniteWaveID": 7001, "MonsterGroupIDList": [7001], "ParamList": [{"Value": 0}, {"Value": 2}]}],
            groups=[{"InfiniteMonsterGroupID": 7001, "MonsterList": [4014020, 4014020], "EliteGroup": 168}])
        wave = {"infinite_wave_id": 7001, "elite_group": 167, "param_list": [0, 1]}
        self.assertEqual(tables.wave(wave) | {}, {"infinite_wave_id": 7001, "elite_group": 168, "param_list": [0.0, 2.0],
                                                   "monster_group_id_list": [4014020, 4014020]})
        self.assertEqual(tables.hp(4014020, _stage(96, 3, None), wave)["hp"], 5580 * 2 * 400 * 3)
        other = {"infinite_wave_id": 7002, "elite_group": 167, "param_list": [0, 1]}  # not in the files: Hakushin's
        self.assertEqual(tables.wave(other), other)

    def test_voracity_from_the_stage_invasion_table(self):
        from bot.hsr_enemies import voracity
        lv3 = [0.6, 0.8, 1, 3, 1.44]
        hakushin = {"level": 3, "monster_param": lv3, "monster_list": [{"monster_id": 2034010}]}
        tables = self.tables(invasions=[{"StageID": 30511021, "InvasionID": 3, "MonsterInvasionList": [
            {"DBLDCKODNEN": 4014020, "LMEBOHHDIAG": []}, {"DBLDCKODNEN": 2034010, "LMEBOHHDIAG": [0, 1]}]},
            {"StageID": 30511022, "InvasionID": 4, "MonsterInvasionList": [{"XX": 4014020, "YY": []}]}])
        stage = dict(_stage(95, 3, 167, [4014020]), stage_id=30511021, invasion=hakushin)
        self.assertEqual(voracity(4014020, stage, tables), {"voracity": lv3, "corrosion": 3})  # the game's list
        self.assertEqual(voracity(4014020, stage), {})  # Hakushin's alone doesn't list it
        # another level than Hakushin's: its params aren't known, the level is shown
        self.assertEqual(voracity(4014020, dict(stage, stage_id=30511022), tables), {"corrosion": 4})
        # a stage the game's files don't list: Hakushin's
        self.assertEqual(voracity(2034010, dict(stage, stage_id=1), tables), {"voracity": lv3, "corrosion": 3})
        self.assertEqual(voracity(4014020, dict(stage, stage_id=1), tables), {})

    def test_tables_kept_on_disk(self):
        """Fetched once and kept under CACHE_DIR; a failed fetch keeps the copy on disk; a broken file isn't kept."""
        import asyncio
        import os
        import tempfile
        import time
        from pathlib import Path
        from bot.hsr_gamedata import MAX_AGE, TABLES, TableStore
        files = {path: json.dumps(rows).encode()
                 for path, rows in _game_tables(infinite=[], waves=[], groups=[], invasions=[]).items()}
        asked = []

        async def fetch(path):
            asked.append(path)
            return files.get(path)

        with tempfile.TemporaryDirectory() as tmp:
            excel = asyncio.run(TableStore(tmp).get(fetch))
            self.assertEqual(list(excel.monsters), [1])
            self.assertEqual(len(asked), len(TABLES))
            self.assertTrue((Path(tmp) / "hsr_gamedata" / "MonsterConfig.json").exists())
            asked.clear()
            self.assertIsNotNone(asyncio.run(TableStore(tmp).get(fetch)))  # fresh on disk: nothing fetched
            self.assertEqual(asked, [])
            old = time.time() - MAX_AGE - 60
            for f in (Path(tmp) / "hsr_gamedata").iterdir():
                os.utime(f, (old, old))
            files = {path: b"not json" for path in files}
            self.assertEqual(list(asyncio.run(TableStore(tmp).get(fetch)).monsters), [1])  # broken: the old copy kept
            self.assertEqual(len(asked), len(TABLES))
        with tempfile.TemporaryDirectory() as tmp:
            async def nothing(path):
                return None
            self.assertIsNone(asyncio.run(TableStore(tmp).get(nothing)))

    def test_every_enemy_looked_up_in_the_games_files(self):
        """Not only the bosses: every enemy of the floor (and the stage's corroded summons) gets its bars from the
        game's files."""
        import asyncio
        import tempfile
        from bot import hsr_enemies as E
        game = _game_tables(monsters=[{"MonsterID": 2034010, "MonsterTemplateID": 2034010}],
                            templates=[{"MonsterTemplateID": 2034010, "JsonConfig": "Config/x.json"}])
        game["Config/x.json"] = {"MaxMonsterPhase": 2, "PhaseList": [{}, {"PhaseMaxHPRatio": {"Value": 1.5}}]}

        class Resp:
            def __init__(self, data): self.data, self.status = data, 200 if data is not None else 404
            async def __aenter__(self): return self
            async def __aexit__(self, *a): return False
            async def json(self, content_type=None): return self.data
            async def read(self): return json.dumps(self.data).encode()

        class Session:
            def get(self, url): return Resp(game.get(url[len(E.GAME_DATA) + 1:]))

        season = [{"id": 1, "event_id_list1": [_stage(90, 1, None, [2034010, 1002010])]}]
        tables = E.Tables([], [], [], {})
        with tempfile.TemporaryDirectory() as tmp:
            lookup = E.HsrEnemies(tmp)
            self.assertTrue(asyncio.run(lookup._own(Session(), "moc", season, tables, "", 1)))
        self.assertEqual(tables.extra, {2034010: {"phases": [1.0, 1.5]}, 1002010: {}})
        self.assertIsNotNone(tables.game)


class HsrDrawTest(unittest.TestCase):
    def test_every_mode_draws_with_enemies(self):
        from bot.hsr_enemies import ELATION_ICON
        pic = Image.new("RGBA", (300, 500), (200, 40, 40, 255))
        for rec in (R.hsr_moc(F.moc()), R.hsr_pf(F.pf()), R.hsr_apoc(F.apoc()), R.hsr_aa(F.aa())):
            for i, team in enumerate(rec.teams):
                team.enemies = [R.Enemy("Lord of Saṃvartasthāyi, Asat Pramad", "boss.png", 120, 86546400, 3),
                                R.Enemy("Missing Picture", "gone.png", 95, 12345678, 2, [1, 1.25])][: 1 + i % 2]
            rec.teams[0].enemies[0].change, rec.teams[0].enemies[0].prev_season = 12.5, "A Long Season Name Over Its Screen"
            rec.teams[0].enemies[0].voracity, rec.teams[0].enemies[0].corrosion = [0.77, 1.2, 1, 3, 1.8], 4
            rec.teams[-1].enemies = []  # not known yet: an empty screen saying so
            lv4 = [0.77, 1.2, 1, 3, 1.8]
            rec.teams[0].waves = [R.Wave([R.Enemy("Autonomous Wand", count=2, hp=306399, icon="boss.png"),
                                          R.Enemy("Security Doggo With A Very Long Name Indeed", count=0, hp=275759, voracity=lv4,
                                                  corrosion=4, icon="gone.png")], True),
                                  R.Wave([R.Enemy("Lord of Saṃvartasthāyi, Asat Pramad", hp=86546400, bars=3, phases=[1, 1, 1.9],
                                                  rank="boss", level=120, voracity=lv4, corrosion=4),
                                          R.Enemy("Daybreak Squadron: Blazeweaver", rank="elite", summon=True, hp=3145675)])]
            img = Image.open(io.BytesIO(draw_records("hsr", "800069903", [rec], {"boss.png": pic, ELATION_ICON: pic})))
            self.assertEqual(img.width, W)
            self.assertGreater(img.height, 700, rec.mode)

    def test_a_mode_not_played(self):
        rec = R.hsr_pf(F.pf())
        rec.teams, rec.empty = [], "No Pure Fiction runs this season yet."
        img = Image.open(io.BytesIO(draw_records("hsr", "800069903", [rec], {})))
        self.assertLess(img.height, 400)

    def test_letters_the_font_lacks(self):
        from bot import card, card_hsr
        from bot.records_hsr import _typeable
        card.FONTS = card.FONTS or card.Fonts()
        self.assertEqual(_typeable("Saṃvartasthāyi", card_hsr._raj("Bold", 15)), "Samvartasthāyi")


class StatsTest(unittest.TestCase):
    def test_profiles_and_cards(self):
        import io
        import json
        import sys
        from types import SimpleNamespace as NS
        from PIL import Image
        sys.path.insert(0, "tests")
        import stats_fakes as F
        from bot import stats
        from bot.stats_card import draw_stats, image_urls
        locs = {"TitleText_3800101": "Phaethon Returns", "MedalName2004": "Endless Ascension IV"}
        assets = NS(data={
            "gi_namecards": {"210189": {"Icon": "/ui/UI_NameCardPic_Chenyu1_P.jpg"}, "210001": {"Icon": "/ui/UI_NameCardPic_0_P.jpg"}},
            "gi_pfps": {"4600": {"IconPath": "/ui/UI_AvatarIcon_Yae_Circle.png"}},
            "hsr_head_icons": {"201308": {"Icon": "SpriteOutput/AvatarRoundIcon/Avatar/1308.png"}},
            "zzz_pfps": {"3201004": {"Icon": "/ui/zzz/IconInterKnot1004.png"}},
            "zzz_namecards": {"3300012": {"Icon": "/ui/zzz/ImgCardBP11.png"}},
            "zzz_titles": {"Titles": {"3800101": {"TitleText": "TitleText_3800101", "ColorA": "00cefb", "ColorB": "0263e5"}}},
            "zzz_medals": {"2004": {"Name": "MedalName2004", "Icon": "/ui/zzz/Tower04.png"}},
        }, zzz_text=locs.get)
        gi = stats.add_enka(stats.genshin_profile("618285856", F.genshin()), assets, F.GI_PLAYER)
        self.assertEqual(gi.headline[0], ("Days active", "812"))
        self.assertEqual(len(gi.regions), 10)
        self.assertEqual(gi.avatar, "https://enka.network/ui/UI_AvatarIcon_Yae_Circle.png")  # the picture picked in game
        self.assertEqual(gi.banner, "https://enka.network/ui/UI_NameCardPic_Chenyu1_P.jpg")
        self.assertEqual(gi.world_level, ("World Level", "9"))
        self.assertEqual(len(gi.namecards), 2)  # unknown name cards are left out
        hsr = stats.add_enka(stats.hsr_profile("800069903", *F.hsr()), assets, F.HSR_PLAYER)
        self.assertEqual(hsr.nickname, "Trailblazer")
        self.assertIn(("Memory of Chaos", "Eternal Stage 12"), hsr.headline)
        self.assertEqual(hsr.avatar, "https://enka.network/ui/hsr/SpriteOutput/AvatarRoundIcon/Avatar/1308.png")
        self.assertEqual(hsr.banner, F.SRR_WALL)  # the phone wallpaper from HoYoLAB
        self.assertIn(("Relics", "2,878"), dict(hsr.groups)["Collection"])
        zzz = stats.add_enka(stats.zzz_profile("1300003409", F.zzz()), assets, F.ZZZ_PLAYER)
        self.assertEqual((zzz.nickname, zzz.level), ("Proxy", 60))
        self.assertEqual(zzz.title, "Phaethon Returns")
        self.assertEqual(zzz.title_colors, ("00cefb", "0263e5"))
        self.assertIn(("Reputation", "Virtuoso"), dict(zzz.groups)["Records"])
        self.assertEqual([m.value for m in zzz.medals], ["30", "6", "12"])
        self.assertEqual(zzz.medals[1].name, "Endless Ascension IV")
        empty = stats.add_enka(stats.zzz_profile("1300003409", F.zzz()), assets, None)  # Enka down: still drawn
        for p in (gi, hsr, zzz, empty):
            self.assertTrue(image_urls(p) or p is empty)
            self.assertEqual(Image.open(io.BytesIO(draw_stats(p, {}))).width, 1200)
        json.dumps(stats.Profile("genshin", "1").__dict__)  # plain data


def _foe(name, hp=1000, **kw):
    return dict({"name": name, "hp": hp, "level": 95, "art": f"{name}.png"}, **kw)


class NotAttemptedTest(unittest.TestCase):
    """A mode not played this season still shows its deepest floor / final battles from the game data, each node with
    a NOT ATTEMPTED YET plate; nodes left out of a run get the same."""

    def test_memory_of_chaos_not_played_shows_the_deepest_floor(self):
        data = F.moc()
        data.has_data, data.floors, data.season = False, [], 1037
        rec = R.hsr_moc(data)
        self.assertEqual([(t.label, t.key, t.attempted, t.members) for t in rec.teams],
                         [("Node 1", "1", False, []), ("Node 2", "2", False, []), ("Starward", "3", False, [])])
        self.assertEqual(rec.headline, [("Stars", "— / 36"), ("Cycles", "—")])
        self.assertEqual((rec.season_id, rec.floor_id, rec.floor_no), ("1037", "", 12))
        self.assertEqual(rec.season, "Lupine Moon · Floor XII · 6 Oct – 17 Nov")
        R.set_enemies(rec, {"1": [_foe("Boss A")], "2": [_foe("Boss B")], "3": [_foe("Boss C")],
                            "_waves": {"1": [{"enemies": [_foe("Boss A", rank="boss")]}]}})
        R.settle(rec)
        self.assertIsNone(rec.empty)  # drawn as a card, not the message
        self.assertEqual([t.enemies[0].name for t in rec.teams], ["Boss A", "Boss B", "Boss C"])
        self.assertEqual(rec.teams[0].waves[0].enemies[0].rank, "boss")

    def test_game_data_not_found_keeps_the_message(self):
        data = F.pf()
        data.has_data = False
        rec = R.hsr_pf(data)
        R.set_enemies(rec, {})
        R.settle(rec)
        self.assertEqual((rec.teams, rec.empty), ([], "No Pure Fiction runs this season yet."))

    def test_hoyolab_names_without_hp_are_not_enough(self):
        data = F.apoc()  # HoYoLAB names the season's bosses, but only the game data has their HP
        data.has_data = False
        data.seasons[0].upper_boss = F.NS(name="Upper", icon="u.png")
        rec = R.hsr_apoc(data)
        self.assertEqual(rec.teams[0].enemies[0].name, "Upper")
        R.settle(rec)
        self.assertEqual(rec.teams, [])
        self.assertTrue(rec.empty)

    def test_a_node_left_out_gets_the_plate(self):
        data = F.apoc()
        data.floors[0].node_2 = None
        rec = R.hsr_apoc(data)
        self.assertEqual([(t.key, t.attempted) for t in rec.teams], [("1", True), ("2", False), ("3", True)])
        self.assertEqual(rec.headline[0], ("Stars", "12 / 12"))  # the run's own totals stay
        R.set_enemies(rec, {"2": [_foe("Lower")]})
        R.settle(rec)
        self.assertEqual([t.key for t in rec.teams], ["1", "2", "3"])
        self.assertEqual(rec.teams[1].enemies[0].name, "Lower")

    def test_season_from_the_game_data_when_hoyolab_has_none(self):
        data = F.pf()
        data.has_data, data.seasons = False, []
        rec = R.hsr_pf(data)
        self.assertEqual((rec.season_id, rec.season), ("", "Floor IV"))
        R.set_season(rec, {"id": "2028", "name": "Fiction Made Truth", "begin": "2026-11-30 04:00:00",
                           "end": "2027-01-11 04:00:00"})
        self.assertEqual((rec.season_id, rec.season), ("2028", "Fiction Made Truth · Floor IV · 30 Nov – 11 Jan"))
        other = R.hsr_pf(data)
        other.season_id = "2027"  # HoYoLAB's own season, not the one the list says: kept as it is
        R.set_season(other, {"id": "2028", "name": "Fiction Made Truth", "begin": "2026-11-30 04:00:00", "end": "2027-01-11 04:00:00"})
        self.assertEqual((other.season_id, other.season), ("2027", "Floor IV"))
        sd = R.zzz_sd(F.NS(schedule_id=0, brief_info=None, fifth_frontier=None, begin_time=None, end_time=None))
        R.set_season(sd, {"id": "62063", "name": "Critical Node", "begin": "2026-12-11 04:00:00", "end": "2026-12-25 03:59:59"})
        self.assertEqual((sd.season_id, sd.starts, sd.season), ("62063", "2026-12-11", "11 Dec – 25 Dec"))

    def test_season_running_now(self):
        import datetime as dt
        from bot.zzz_enemies import running
        index = {"62062": {"begin": "2026-11-27 04:00:00", "end": "2026-12-11 03:59:59"},
                 "62063": {"begin": "2026-12-11 04:00:00", "end": "2026-12-25 03:59:59"},
                 "1035": {"begin": "", "end": ""}, "x": "not a season"}
        self.assertEqual(running(index, dt.datetime(2026, 12, 18))[0], "62063")
        self.assertEqual(running(index, dt.datetime(2026, 12, 11, 3, 30))[0], "62062")
        self.assertIsNone(running(index, dt.datetime(2027, 3, 1)))
        now = R.server_now("hsr", "700000000")  # Europe: UTC+1
        utc = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        self.assertAlmostEqual((now - utc).total_seconds(), 3600, delta=60)

    def test_anomaly_arbitration_not_played(self):
        data = F.aa()
        record = data.records[0]
        record.has_data, record.boss_record = False, None
        for m in record.mini_boss_records:
            m.has_data = False
        rec = R.hsr_aa(data)
        self.assertEqual([(t.label, t.key, t.attempted, t.stage) for t in rec.teams],
                         [("Knight I", "1|K1", False, ""), ("Knight II", "2|K2", False, ""), ("Knight III", "3|K3", False, ""),
                          ("Standard", "|KING", False, "King")])
        self.assertEqual(rec.headline, [("Stars", "—"), ("Cycles", "—")])
        self.assertEqual(rec.season, "Knights of the Scale · 13 Oct – 24 Nov")

    def test_anomaly_arbitration_a_knight_and_the_king_left_out(self):
        data = F.aa()
        data.records[0].mini_boss_records[1].has_data = False
        data.records[0].boss_record = None
        rec = R.hsr_aa(data)
        self.assertEqual([(t.label, t.attempted) for t in rec.teams],
                         [("Knight I", True), ("Knight II", False), ("Knight III", True), ("Standard", False)])

    def test_shiyu_defense_not_played(self):
        data = F.sd()
        data.brief_info, data.fifth_frontier = None, None
        rec = R.zzz_sd(data)
        self.assertEqual([(t.label, t.key, t.attempted) for t in rec.teams],
                         [("Battle 1", "battle:1", False), ("Battle 2", "battle:2", False), ("Battle 3", "battle:3", False)])
        self.assertEqual((rec.headline, rec.season_id), ([("Score", "—"), ("Top", "—")], "62059"))

    def test_shiyu_defense_a_battle_left_out(self):
        data = F.sd()
        data.fifth_frontier.layers = [data.fifth_frontier.layers[0], data.fifth_frontier.layers[2]]  # battles 1 and 3
        rec = R.zzz_sd(data)
        found = {"62059051": [_foe("A")], "62059053": [_foe("C")], "battle:1": [_foe("A")], "battle:2": [_foe("B")],
                 "battle:3": [_foe("C")]}
        R.set_enemies(rec, found)
        R.settle(rec)
        self.assertEqual([(t.label, t.attempted, t.enemies[0].name) for t in rec.teams],
                         [("Battle 1", True, "A"), ("Battle 2", False, "B"), ("Battle 3", True, "C")])

    def test_deadly_assault_not_played(self):
        rec = R.zzz_da(F.NS(id=0, has_data=False, challenges=[], hard_challenges=[], start_time=None, end_time=None))
        self.assertEqual([(t.label, t.key, t.attempted, t.stage) for t in rec.teams],
                         [("Boss 1", "1", False, ""), ("Boss 2", "2", False, ""), ("Boss 3", "3", False, ""),
                          ("Adversity", "adversity", False, "Adversity Mode")])
        self.assertEqual(rec.headline, [("Score", "—"), ("Stars", "—"), ("Top", "—")])
        self.assertEqual((rec.season_id, rec.starts), ("", ""))

    def test_deadly_assault_bosses_by_their_place(self):
        data = F.da()
        data.challenges = [data.challenges[2], data.challenges[0]]  # Pompey (the game's 3rd), then the Butcher (1st)
        data.hard_challenges = []
        rec = R.zzz_da(data)
        pompey, butcher, marionette = _foe("Notorious - Pompey"), _foe("Notorious - Dead End Butcher"), _foe("Notorious - Marionette")
        R.set_enemies(rec, {"1": [butcher], "2": [marionette], "3": [pompey], "adversity": [_foe("Priest")],
                            "name:notoriouspompey": [dict(pompey)], "name:notoriousdeadendbutcher": [dict(butcher)]})
        R.settle(rec)
        self.assertEqual([(t.label, t.attempted, t.enemies[0].name) for t in rec.teams],
                         [("Boss 1", True, "Notorious - Dead End Butcher"), ("Boss 2", False, "Notorious - Marionette"),
                          ("Boss 3", True, "Notorious - Pompey"), ("Adversity", False, "Priest")])
        self.assertEqual(rec.teams[0].members[0].id, "1191")

    def test_deadly_assault_bosses_not_placed_drop_the_plates(self):
        data = F.da()
        data.challenges = data.challenges[:2]
        rec = R.zzz_da(data)
        R.set_enemies(rec, {"2": [_foe("Someone else")], "3": [_foe("Third")]})  # the Butcher isn't in the game data
        R.settle(rec)
        self.assertEqual([(t.label, t.attempted) for t in rec.teams], [("Boss 1", True), ("Boss 2", True), ("Adversity", True)])

    def test_cards_draw_the_plates(self):
        hsr = R.hsr_moc(F.moc())
        hsr.teams[1] = R.untried("Node 2", "2", enemies=[R.Enemy("Boss", hp=1000, level=95)])
        hsr.teams[2].attempted, hsr.teams[2].members = False, []
        img = Image.open(io.BytesIO(draw_records("hsr", "800069903", [hsr], {})))
        self.assertEqual(img.width, W)
        empty = R.hsr_moc(F.moc())
        empty.teams = [R.untried(f"Node {i}", str(i), enemies=[R.Enemy("Boss", hp=1000)]) for i in (1, 2, 3)]
        empty.headline = [("Stars", "— / 36"), ("Cycles", "—")]
        self.assertEqual(Image.open(io.BytesIO(draw_records("hsr", "800069903", [empty], {}))).width, W)
        zzz = R.zzz_da(F.NS(id=0, has_data=False, challenges=[], hard_challenges=[], start_time=None, end_time=None))
        for t in zzz.teams:
            t.enemies = [R.Enemy("Boss", hp=1000, level=70)]
        sd = R.zzz_sd(F.sd())
        sd.teams[2] = R.untried("Battle 3", "battle:3", enemies=[R.Enemy("Boss", hp=1000, level=70)])
        img = Image.open(io.BytesIO(draw_records("zzz", "1300003409", [zzz, sd], {})))
        self.assertGreater(img.height, 900)
