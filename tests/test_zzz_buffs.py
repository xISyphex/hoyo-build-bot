"""The ZZZ build card's "initial > buffed" stats (bot/zzz_buffs.py) and their short panel names."""

from __future__ import annotations

import asyncio
import io
import tempfile
import unittest

from PIL import Image, ImageDraw

from bot import card_zzz, zzz_buffs as zb
from bot.card import H, W, draw_card
from bot.effective import EffectiveStats
from bot.games import zenless
from tests.test_parsers import fixture, load_assets, stats

# Effect texts as Hakushin has them (colour tags included), trimmed to what the tests need
DRAGONFIRE = {
    "1": "CRIT Rate increases by <color=#2BAD00>20%</color>. When the equipper activates an <color=#FFFFFF>EX Special "
         "Attack</color> or enters combat, their <color=#FF5521>Fire DMG</color> increases by <color=#2BAD00>20%</color> and "
         "their <color=#FF5521>Fire Sharp DMG</color> increases by <color=#2BAD00>10%</color> for 25s.",
    "5": "CRIT Rate increases by <color=#2BAD00>28%</color>. When the equipper activates an EX Special Attack or enters "
         "combat, their Fire DMG increases by <color=#2BAD00>32%</color> and their Fire Sharp DMG increases by 16% for 25s.",
}
SUNBRINGER_CORE = (
    "When a CRIT is triggered, Sharp DMG doesn't receive the CRIT DMG Bonus. For every 1% of Sunbringer's initial CRIT "
    "DMG, her initial CRIT Rate increases by 0.35%.\nUpon entering combat, Sunbringer gains the <Term:1000063></Term> "
    "effect, increasing CRIT Rate by <color=#2BAD00>40%</color> and ignoring <color=#2BAD00>20%</color> of the target's DEF "
    "when dealing DMG.\nGash Buildup Rate from Eldreda's and Lindverne's <color=#FFFFFF>Assist Follow-Up</color> increases "
    "by 15%, and DMG dealt increases by 20%.")
TEXTS = {
    "sets": {
        "34300": {"2": "DEF +16%", "4": "The equipper's CRIT Rate increases by 12%. When the equipper deals Fire Sharp DMG, "
                                        "they ignore 20% of the enemy's DEF."},
        "34200": {"2": "DEF +16%", "4": "The equipper's DMG increases by 15%. When the equipper's initial DEF is at least "
                                        "1,000/1,800, CRIT Rate increases by 8/16%."},
        "33100": {"2": "HP +10%", "4": "When using EX Special Attack, Chain Attack, or Ultimate, CRIT Rate increases by 4%, "
                                       "stacking up to 3 times and lasting 15s. Repeated triggers reset the duration. When "
                                       "having 3 stacks of this effect, Sheer DMG increases by 10%."},
    },
    "weapons": {"14160": DRAGONFIRE},
    "agents": {"1601": {"passive": {"1": ["No buffs yet."], "7": [SUNBRINGER_CORE, "Mark of a Leader."]},
                        "mindscapes": {"4": "DMG dealt by Sunbringer increases by 10%.", "6": "CRIT DMG increases by 99%."}}},
}


def _disc(slot: int, suit: int, main: tuple[int, int]) -> dict:
    return {"Slot": slot, "Equipment": {"Id": int(f"{suit // 100}4{slot}"), "Level": 15,
                                        "MainPropertyList": [{"PropertyId": main[0], "PropertyValue": main[1], "PropertyLevel": 1}],
                                        "RandomPropertyList": []}}


def _sunbringer(mindscape: int = 4, suit: int = 34300) -> dict:
    mains = [(11103, 550), (12103, 79), (13103, 46), (20103, 600), (31603, 750), (13102, 1200)]
    return {"Id": 1601, "Level": 60, "PromotionLevel": 6, "TalentLevel": mindscape, "CoreSkillEnhancement": 6,
            "SkillLevelList": [], "Weapon": {"Id": 14160, "Level": 60, "BreakLevel": 5, "UpgradeLevel": 1},
            "EquippedList": [_disc(i + 1, suit if i < 4 else 31000, m) for i, m in enumerate(mains)]}


def _rows(build) -> dict[str, tuple[str, str | None]]:
    return {zb.label(s.name): (s.value, s.buffed) for s in build.stats}


class LabelTest(unittest.TestCase):
    def test_short_names(self):
        cases = {"Fire DMG Bonus": "Fire DMG", "Physical DMG Bonus": "Phys. DMG", "CRIT Rate": "CR",
                 "CRIT DMG": "CDMG", "PEN Ratio": "PEN%", "Energy Regen": "ER", "Anomaly Proficiency": "AP",
                 "Laceration DMG": "Lac. DMG", "Automatic Sharpness Accumulation": "Auto Sharp.", "Sheer Force": "Sheer F.",
                 "Automatic Adrenaline Accumulation": "Auto Adren.", "Sheer DMG Bonus": "Sheer DMG",
                 "All-Attribute RES PEN": "All RES PEN", "Fire RES PEN": "Fire RES PEN", "Physical RES PEN": "Phys. RES PEN",
                 "Electric RES PEN": "Elec. RES PEN"}
        for name, short in cases.items():
            self.assertEqual(zb.label(name), short)

    def test_every_panel_stat_fits_without_cutting(self):
        # The longest a name can be beside an initial and a buffed value: the panel's own fonts and widths
        card_zzz.FONTS = card_zzz.FONTS or card_zzz.Fonts()
        draw = ImageDraw.Draw(Image.new("RGB", (4, 4)))
        f = card_zzz.FONTS
        gap, x = card_zzz.LABEL_GAP, card_zzz.LABEL_X
        two = 272 - 10 - draw.textlength("224.4%", font=f.sub) - 18 - draw.textlength("184.4%", font=f.label) - gap - x
        one = 272 - 10 - draw.textlength("1.50", font=f.sub) - gap - x
        # RES PEN rows start at 0.0% (no property), beside the widest buffed value up to 399.9%
        widest = max(draw.textlength(f"{v / 10:.1f}%", font=f.sub) for v in range(1000, 4000))
        res = 272 - 10 - widest - 18 - draw.textlength("0.0%", font=f.label) - gap - x
        res_pen = [s.name for e in zb.ELEMENTS for s in zenless.res_pen_rows(e)]
        for name in [n for n, _ in zenless.GROUPS.values()] + [zenless.SHARP_DMG] + res_pen:
            with self.subTest(name=name):
                text = zb.label(name).upper()
                # stats no buff changes (Sharpness, Adrenaline) only ever show one value
                room = one if "Accumulation" in name else res if "RES PEN" in name else two
                self.assertFalse(text.endswith("…"))
                self.assertLessEqual(draw.textlength(text, font=f.tiny), room, text)


    def test_every_disc_stat_fits_without_cutting(self):
        # Disc cartridges use the panel's short names, "%" kept; widths from draw_card's grid and _cartridge
        card_zzz.FONTS = card_zzz.FONTS or card_zzz.Fonts()
        draw = ImageDraw.Draw(Image.new("RGB", (4, 4)))
        f = card_zzz.FONTS
        screen = round((card_zzz.W - 16 - 720 - 10) / 2) - 10  # a cartridge's screen
        mains = [11103, 12103, 13103, 11102, 12102, 13102, 20103, 21103, 31203, 23103, 31402, 12202, 30502,
                 31503, 31603, 31703, 31803, 31903, 32303]
        subs = [11103, 11102, 12103, 12102, 13103, 13102, 20103, 21103, 31203, 23203]
        self.assertEqual(card_zzz.disc_label(zenless._prop_stat(21103, 4800)), "CDMG")
        self.assertEqual(card_zzz.disc_label(zenless._prop_stat(12102, 300)), "ATK%")
        self.assertEqual(card_zzz.disc_label(zenless._prop_stat(23103, 2400)), "PEN%")
        for pid in mains:
            stat = zenless._prop_stat(pid, 4800)
            with self.subTest(main=stat.name):
                text = card_zzz.disc_label(stat).upper()
                self.assertLessEqual(draw.textlength(text, font=f.small), screen - 86 - 36, text)
                # the value in full beside an unfinished disc's level, at least a size down
                width = draw.textlength("48.0%" if stat.value.endswith("%") else "2,200", font=f.mid)
                self.assertLessEqual(86 + width + 8 + draw.textlength("+12", font=f.sub), screen - 6)
        for pid in subs:
            stat = zenless._prop_stat(pid, 4800)
            with self.subTest(sub=stat.name):
                text = card_zzz.disc_label(stat).upper()
                room = screen - 10 - 5 * 8 - 8 - draw.textlength("28.8%", font=f.sub) - 8 - 10
                self.assertLessEqual(draw.textlength(text, font=f.sub), room, text)


class ParseTest(unittest.TestCase):
    def keys(self, text):
        return {(b.key, b.value) for b in zb.parse(text)}

    def test_weapon_passive_at_each_refinement(self):
        # Fire Sharp DMG isn't Fire DMG: it is Sharp DMG, for a Fire agent only
        self.assertEqual(self.keys(DRAGONFIRE["1"]), {("CR", 20), ("Fire DMG", 20), ("Sharp DMG", 10)})
        self.assertEqual(self.keys(DRAGONFIRE["5"]), {("CR", 28), ("Fire DMG", 32), ("Sharp DMG", 16)})
        sharp = [b for b in zb.parse(DRAGONFIRE["1"]) if b.key == "Sharp DMG"]
        self.assertEqual(sharp[0].element, "Fire")

    def test_sharp_dmg(self):
        self.assertEqual(self.keys("The equipper's CRIT Rate increases by 25%, and Electric DMG increases by 15%. When the "
                                   "equipper uses an EX Special Attack or triggers Maim, Electric Sharp DMG dealt increases by "
                                   "10% for 40s."), {("CR", 25), ("Electric DMG", 15), ("Sharp DMG", 10)})
        # only Stun equippers give it, to the squad
        buffs = zb.parse("If the equipper is a Stun character, using an EX Special Attack increases all squad members' "
                         "Sharp DMG dealt by 8% for 25s.")
        self.assertEqual([(b.key, b.value, b.specialty) for b in buffs], [("Sharp DMG", 8, "Stun")])
        self.assertEqual(self.keys("When a CRIT is triggered, Sharp DMG doesn't receive the CRIT DMG Bonus."), set())

    def test_core_passive_leaves_formulas_and_other_skills_out(self):
        self.assertEqual(self.keys(SUNBRINGER_CORE), {("CR", 40)})

    def test_one_skills_dmg_is_not_a_stat(self):
        self.assertEqual(self.keys("Ultimate DMG increases by 20%. Launching an Ultimate increases the equipper's ATK by 15% for 12s."),
                         {("ATK%", 15)})
        self.assertEqual(self.keys("Basic Attack: Shimotsuki DMG increases by 60%."), set())
        self.assertEqual(self.keys("Nekomata's EX Special Attack and Dodge Counter deal 35% more DMG on hit."), set())

    def test_stacks_and_pairs(self):
        self.assertEqual(self.keys("For each stack, the equipper's ATK increases by 4%, and CRIT Rate increases by 4%. "
                                   "The effect can stack up to 3 times and lasts for 15s."), {("ATK%", 12), ("CR", 12)})
        self.assertEqual(self.keys("Fire DMG and Electric DMG increases by 15%."), {("Fire DMG", 15), ("Electric DMG", 15)})
        self.assertEqual(self.keys("While off-field, the equipper's Energy Regen increases by 0.6/s."), {("ER", 0.6)})

    def test_conditions_on_the_agent(self):
        buffs = zb.parse("When the equipper is a Stun character and uses an EX Special Attack, increases CRIT DMG of all "
                         "squad members by 15%.")
        self.assertEqual([(b.key, b.value, b.specialty) for b in buffs], [("CDMG", 15, "Stun")])

    def test_others_and_enemies_are_left_out(self):
        self.assertEqual(self.keys("Her ATK increases by 20%, and other squad members' ATK increases by 15% for 50s."), {("ATK%", 20)})
        self.assertEqual(self.keys("All units' CRIT Rate against the struck enemy increases by 12% for 12s."), set())
        self.assertEqual(self.keys("When attacked, reduces the attacker's DMG by 6% for 12s."), set())


class ResPenTest(unittest.TestCase):
    def keys(self, text):
        return {(b.key, b.value) for b in zb.parse(text)}

    def test_ignoring_res_is_res_pen(self):
        self.assertEqual(self.keys("The equipper's DMG ignores 20% of the target's Physical DMG RES."), {("Physical RES PEN", 20)})
        self.assertEqual(self.keys("The equipper's Impact increases by 30, and their DMG ignore 15% of the target's Fire DMG "
                                   "RES."), {("Impact", 30), ("Fire RES PEN", 15)})
        self.assertEqual(self.keys("When the equipper's Basic Attack hits an enemy, their ATK increases by 10%, and their DMG "
                                   "ignores 15% of the target's Wind DMG RES for 16s."), {("ATK%", 10), ("Wind RES PEN", 15)})
        self.assertEqual(self.keys("At 2 stacks of Battle Edge, the equipper gains Bonechill: Their DMG ignores 20% of the "
                                   "target's Ice DMG RES."), {("Ice RES PEN", 20)})
        # all-attribute, the squad's own included
        self.assertEqual(self.keys("When Zhao switches out of being the active character, all squad members' DMG ignores 15% "
                                   "of the target's All-Attribute DMG RES for 50s."), {("RES PEN", 15)})
        self.assertEqual(self.keys("Phoenix ignores 15% of the targets' All-Attribute DMG RES."), {("RES PEN", 15)})
        self.assertEqual(self.keys("Hitting an enemy with an EX Special Attack causes Starlight - Billy's DMG to ignore 18% "
                                   "Physical DMG RES for 45s."), {("Physical RES PEN", 18)})
        # Sunbringer M1: "DMG dealt by skills" is all of hers
        self.assertEqual(self.keys("Sunbringer's Gash Buildup Rate increases by 10%, and DMG dealt by skills ignores 15% of the "
                                   "enemy's Fire DMG RES."), {("Fire RES PEN", 15)})

    def test_written_as_res_pen(self):
        self.assertEqual(self.keys("Fire RES PEN increases by 10%."), {("Fire RES PEN", 10)})
        self.assertEqual(self.keys("The equipper's All-Attribute RES PEN increases by 8%."), {("RES PEN", 8)})
        self.assertEqual(self.keys("All squad members' RES PEN increases by 5%."), {("RES PEN", 5)})

    def test_one_skills_or_debuffs_are_left_out(self):
        for text in (
            "Each stack of Heartstring allows the equipper's Chain Attack and Ultimate to ignore 12.5% of the target's Fire DMG "
            "RES, stacking up to 2 times and lasting 30s.",
            "Yidhari's Basic Attacks and EX Special Attacks ignore 20% of targets' Ice DMG RES.",
            "When an Ultimate or EX Special Attack deals DMG, it ignores 15% of the target's Ether DMG RES.",
            "Corrode Bone DMG ignores 10% of the target's Electric DMG RES.",
            "DMG dealt by Kafka's Lightning Surge ignores 15% of the target's All-Attribute DMG RES.",
            "When Dreamer's Nursery Rhyme deals additional DMG, ignore 18% of enemy All-Attribute DMG RES.",
            "When squad members deal Windswept DMG, 20% of the target's Wind DMG RES is ignored.",
            "The benefits of Abloom from Anomaly Proficiency are raised to 130% of the original value, and 15% of the "
            "target's All-Attribute DMG RES is ignored.",
            "When Fire Suppression is triggered, 1 stack of Charge is consumed, causing the current move to ignore 25% of the "
            "target's Fire DMG RES.",
            # lowering the enemy's RES is a debuff, not the agent's stat
            "When Astra Yao's attack hits an enemy, the target's All-Attribute DMG RES is reduced by 6%.",
            "When an enemy is hit, reduce the target's Fire DMG RES by 10%.",
        ):
            with self.subTest(text=text[:40]):
                self.assertEqual({k for k, _ in self.keys(text) if "RES" in k}, set())


class ApplyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()

    def test_sunbringer(self):
        build = zenless.parse_character(self.assets, _sunbringer())
        self.assertEqual(build.calc["element"], "Fire")
        self.assertEqual(build.calc["sets"], {"34300": 4, "31000": 2})
        rows = _rows(zb.apply(build, TEXTS))
        initial = float(rows["CR"][0].rstrip("%"))
        # Dragonfire Mirage 20% + Eternal Day 40% + Monument of the Star 12%
        self.assertEqual(rows["CR"][1], f"{initial + 72:.1f}%")
        self.assertEqual(rows["Fire DMG"], ("30.0%", "60.0%"))  # Dragonfire 20% + Mindscape 4's 10% DMG
        self.assertEqual(rows["CDMG"][1], None)  # Mindscape 6 isn't unlocked
        self.assertEqual(rows["Lac. DMG"], ("150.0%", None))
        self.assertEqual(rows["Sharp DMG"], ("0.0%", "10.0%"))  # Dragonfire's Fire Sharp DMG
        self.assertEqual(rows["Auto Sharp."], ("1.50", None))
        self.assertIsNone(rows["HP"][1])

    def test_armorer_panel_has_sharp_dmg_instead_of_ap_and_am(self):
        build = zenless.parse_character(self.assets, _sunbringer())
        names = [s.name for s in build.stats]
        self.assertEqual(names[names.index("Laceration DMG") + 1], "Sharp DMG Bonus")
        self.assertIn("Sharp DMG Bonus", build.calc["highlight"])
        shown = [zb.label(s.name) for s in card_zzz.panel_rows(zb.apply(build, TEXTS))]
        self.assertNotIn("AP", shown)
        self.assertNotIn("AM", shown)
        self.assertNotIn("ATK", shown)  # Syphex: Armorers don't use ATK either
        self.assertIn("HP", shown)
        self.assertIn("DEF", shown)
        self.assertIn("Sharp DMG", shown)
        # an Armorer that counts ATK% as effective keeps the ATK row
        self.assertIn("ATK", [zb.label(s.name) for s in card_zzz.panel_rows(zb.apply(build, TEXTS), {"ATK%"})])
        # without a buff it still shows, at 0%
        bare = dict(TEXTS, weapons={})
        self.assertIn("Sharp DMG", [zb.label(s.name) for s in card_zzz.panel_rows(zb.apply(build, bare))])
        # Claret: her W-Engine's Electric Sharp DMG, not Sunbringer's Fire one
        claret = dict(_sunbringer(), Id=1611, Weapon={"Id": 14160, "Level": 60, "BreakLevel": 5, "UpgradeLevel": 1})
        rows = _rows(zb.apply(zenless.parse_character(self.assets, claret), TEXTS))
        self.assertEqual(rows["Sharp DMG"], ("0.0%", None))

    def test_rupture_and_attack_drop_ap_and_am_others_keep_them(self):
        profile = zenless.parse_profile(self.assets, "1300003409", fixture("zzz.json"))
        anby, yixuan = profile.characters
        self.assertNotIn("Sharp DMG Bonus", [s.name for s in yixuan.stats])
        for agent, specialty, keeps in ((anby, "Stun", True), (yixuan, "Rupture", False), (anby, "Attack", False),
                                        (anby, "Anomaly", True)):
            with self.subTest(specialty=specialty):
                agent.calc = {**agent.calc, "specialty": specialty}
                shown = [zb.label(s.name) for s in card_zzz.panel_rows(agent)]
                self.assertEqual("AP" in shown, keeps)
                self.assertEqual("AM" in shown, keeps)

    def test_anomaly_drops_def_and_impact_attack_drops_def(self):
        # Syphex: Anomaly agents (Jane) don't use DEF or Impact, Attack agents (Ellen) don't use DEF; the rest keep them
        anby = zenless.parse_profile(self.assets, "1300003409", fixture("zzz.json")).characters[0]
        base_rows = [zb.label(s.name) for s in card_zzz.panel_rows(anby)]
        self.assertIn("DEF", base_rows)
        self.assertIn("Impact", base_rows)
        for specialty, def_, impact in (("Anomaly", False, False), ("Attack", False, True), ("Stun", True, True),
                                        ("Support", True, True), ("Defense", True, True), ("Rupture", True, True)):
            with self.subTest(specialty=specialty):
                anby.calc = {**anby.calc, "specialty": specialty}
                shown = [zb.label(s.name) for s in card_zzz.panel_rows(anby)]
                self.assertEqual("DEF" in shown, def_)
                self.assertEqual("Impact" in shown, impact)
                self.assertEqual([r for r in base_rows if r in shown], shown)  # nothing else changes, order kept
        # Jane: her effective stats (no DEF) keep AP and AM, drop DEF and Impact
        anby.calc = {**anby.calc, "specialty": "Anomaly"}
        shown = [zb.label(s.name) for s in card_zzz.panel_rows(anby, {"ATK%", "AP", "PEN Ratio"})]
        self.assertNotIn("DEF", shown)
        self.assertNotIn("Impact", shown)
        self.assertIn("AP", shown)
        # an agent that counts DEF% as effective keeps the DEF row
        anby.calc = {**anby.calc, "specialty": "Attack"}
        self.assertIn("DEF", [zb.label(s.name) for s in card_zzz.panel_rows(anby, {"CRIT Rate", "DEF%"})])

    def test_effective_ap_keeps_its_row(self):
        # Miyabi (Attack) counts AP as effective: her AP row stays, AM still goes
        anby = zenless.parse_profile(self.assets, "1300003409", fixture("zzz.json")).characters[0]
        anby.calc = {**anby.calc, "specialty": "Attack"}
        shown = [zb.label(s.name) for s in card_zzz.panel_rows(anby, {"CRIT Rate", "CRIT DMG", "ATK%", "AP"})]
        self.assertIn("AP", shown)
        self.assertNotIn("AM", shown)
        self.assertNotIn("DEF", shown)
        self.assertIn("Impact", shown)

    def test_effective_extras_survive_refresh(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            store = EffectiveStats(tmp)
            store.table["zzz"].update({"1091": ["CRIT Rate", "CRIT DMG", "ATK%"], "1601": ["CRIT Rate", "DEF%", "CRIT DMG"],
                                       "1371": ["CRIT Rate", "CRIT DMG", "HP%"]})
            store._save()
            reread = EffectiveStats(tmp)
            self.assertEqual(reread.table["zzz"]["1091"], ["CRIT Rate", "CRIT DMG", "ATK%"])  # not written into the file
            miyabi = SimpleNamespace(game="zzz", character_id=1091)
            self.assertEqual(reread.wanted(miyabi), {"CRIT Rate", "CRIT DMG", "ATK%", "AP"})
            self.assertEqual(reread.wanted(SimpleNamespace(game="zzz", character_id="1601")),
                             {"CRIT Rate", "DEF%", "CRIT DMG", "PEN"})
            self.assertEqual(reread.wanted(SimpleNamespace(game="zzz", character_id="1371")), {"CRIT Rate", "CRIT DMG", "HP%"})
            # AP and flat PEN discs count for them now
            self.assertEqual(zenless._prop_stat(31203, 9).name, "AP")
            self.assertEqual(zenless._prop_stat(23203, 9).name, "PEN")

    def test_fixes_by_hand(self):
        # Thorned Rose: the CRIT Rate needs 1,000 / 1,800 initial DEF (Sunbringer has more than 1,800 here)
        build = zenless.parse_character(self.assets, _sunbringer(mindscape=0, suit=34200))
        rows = _rows(zb.apply(build, TEXTS))
        initial = float(rows["CR"][0].rstrip("%"))
        self.assertGreaterEqual(int(rows["DEF"][0].replace(",", "")), 1800)
        self.assertEqual(rows["CR"][1], f"{initial + 20 + 40 + 16:.1f}%")
        self.assertEqual(rows["Fire DMG"], ("30.0%", "65.0%"))  # Dragonfire 20% + Thorned Rose 15% DMG

    def test_rupture_rows(self):
        yixuan = zenless.parse_profile(self.assets, "1300003409", fixture("zzz.json")).characters[1]
        s = stats(yixuan)
        hp, atk = (int(s[k].replace(",", "")) for k in ("HP", "ATK"))
        self.assertEqual(s["Sheer Force"], f"{int(atk * 0.3 + hp * 0.1):,}")
        self.assertEqual(zb.label("Sheer Force"), "Sheer F.")
        self.assertIn("Sheer F.", [zb.label(st.name) for st in card_zzz.panel_rows(yixuan)])
        yixuan.calc = {**yixuan.calc, "sets": {"33100": 4}}  # as if she wore Yunkui Tales
        rows = _rows(zb.apply(yixuan, TEXTS))
        self.assertEqual(rows["Sheer DMG"], ("0.0%", "10.0%"))  # a row of its own, from 0%

    def test_res_pen_rows(self):
        # no property on Enka: both rows at 0%, after PEN, the agent's own element only
        build = zenless.parse_character(self.assets, _sunbringer(mindscape=0))
        names = [s.name for s in build.stats]
        self.assertEqual(names[names.index("PEN") + 1:names.index("PEN") + 3], ["All-Attribute RES PEN", "Fire RES PEN"])
        self.assertEqual(sum("RES PEN" in n for n in names), 2)
        rows = _rows(zb.apply(build, TEXTS))
        self.assertEqual((rows["All RES PEN"], rows["Fire RES PEN"]), (("0.0%", None), ("0.0%", None)))
        shown = [zb.label(s.name) for s in card_zzz.panel_rows(zb.apply(build, TEXTS))]
        self.assertIn("All RES PEN", shown)  # always shown, dim at 0%
        self.assertIn("Fire RES PEN", shown)
        # buffs that raise them: her M1, an all-attribute one, and another element's (left out)
        texts = dict(TEXTS, agents={"1601": {"passive": {}, "mindscapes": {
            "1": "Sunbringer's Gash Buildup Rate increases by 10%, and DMG dealt by skills ignores 15% of the enemy's Fire DMG RES.",
            "2": "When Sunbringer attacks, all squad members' DMG ignores 10% of the target's All-Attribute DMG RES.",
            "3": "The equipper's DMG ignores 20% of the target's Physical DMG RES."}}})
        rows = _rows(zb.apply(zenless.parse_character(self.assets, _sunbringer(mindscape=3)), texts))
        self.assertEqual(rows["Fire RES PEN"], ("0.0%", "15.0%"))
        self.assertEqual(rows["All RES PEN"], ("0.0%", "10.0%"))
        self.assertNotIn("Phys. RES PEN", rows)

    def test_dmg_rows_then_res_pen_last(self):
        # Syphex: the DMG% stats at the bottom, above All RES PEN, the element's RES PEN last; the rest keep their order
        def check(shown):
            dmg = [i for i, n in enumerate(shown) if n.endswith(" DMG")]
            self.assertTrue(dmg)
            self.assertEqual(shown[-2], "All RES PEN")
            self.assertTrue(shown[-1].endswith("RES PEN") and shown[-1] != "All RES PEN")
            self.assertEqual(dmg, list(range(len(shown) - 2 - len(dmg), len(shown) - 2)))
            self.assertNotIn("CDMG", [shown[i] for i in dmg])
            return shown

        sun = zb.apply(zenless.parse_character(self.assets, _sunbringer()), TEXTS)
        shown = check([zb.label(s.name) for s in card_zzz.panel_rows(sun)])
        self.assertEqual(shown, ["HP", "DEF", "Impact", "CR", "CDMG", "Auto Sharp.", "Fire DMG", "Lac. DMG",
                                 "Sharp DMG", "All RES PEN", "Fire RES PEN"])
        yixuan = zenless.parse_profile(self.assets, "1300003409", fixture("zzz.json")).characters[1]
        yixuan.calc = {**yixuan.calc, "sets": {"33100": 4}}
        shown = check([zb.label(s.name) for s in card_zzz.panel_rows(zb.apply(yixuan, TEXTS))])
        self.assertIn("Sheer DMG", shown[-5:])
        self.assertLess(shown.index("Sheer F."), shown.index("Sheer DMG"))
        anomaly = zb.apply(zenless.parse_character(self.assets, _sunbringer()), TEXTS)
        anomaly.calc = {**anomaly.calc, "specialty": "Anomaly"}
        shown = check([zb.label(s.name) for s in card_zzz.panel_rows(anomaly)])
        self.assertLess(shown.index("AM"), shown.index("Fire DMG"))

    def test_most_rows_fit_without_cutting(self):
        # A Stun agent keeps AP, AM, DEF and Impact: with PEN Ratio, Energy Regen, element DMG and both RES PEN rows, plus one
        # more, every name and value fits in the panel, nothing cut with "..."
        from bot import card as base
        build = zb.apply(zenless.parse_character(self.assets, _sunbringer(mindscape=6)), TEXTS)
        build.calc = {**build.calc, "specialty": "Stun"}
        extra = [zenless.Stat("PEN Ratio", "24.0%"), zenless.Stat("Energy Regen", "1.20"), zenless.Stat("Anomaly Mastery", "150"),
                 zenless.Stat("Anomaly Proficiency", "420")]
        build.stats = [s for s in build.stats if zb.label(s.name) not in ("PEN%", "ER", "AM", "AP")] + extra
        self.assertGreaterEqual(len(card_zzz.panel_rows(build)), 16)
        cut = []
        real = base._fit_text

        def fit(draw, text, font, width):
            out = real(draw, text, font, width)
            if out != text:
                cut.append(text)
            return out

        base._fit_text = fit
        try:
            draw_card(build, {}, "1300003409", {"CRIT Rate", "CRIT DMG", "DEF%"})
        finally:
            base._fit_text = real
        self.assertEqual(cut, [])

    def test_no_texts_changes_nothing(self):
        build = zenless.parse_character(self.assets, _sunbringer())
        self.assertIs(zb.apply(build, {}), build)

    def test_card_draws_both_columns(self):
        build = zb.apply(zenless.parse_character(self.assets, _sunbringer(mindscape=6)), TEXTS)
        png = draw_card(build, {}, "1300003409", {"CRIT Rate", "CRIT DMG", "DEF%"})
        self.assertEqual(Image.open(io.BytesIO(png)).size, (W, H))


class StoreTest(unittest.TestCase):
    def test_zzz_texts_are_read_and_saved(self):
        pages = {
            "manifest.json": {"zzz": {"live": "3.4"}},
            "zzz/3.4/character.json": {"1601": {}},
            "zzz/3.4/en/character/1601.json": {"fairy_recommend": {"part_sub_list": [20103]},
                                                "passive": {"level": {"1601507": {"level": 7, "desc": [SUNBRINGER_CORE]}}},
                                                "talent": {"4": {"desc": "DMG dealt by Sunbringer increases by 10%."}}},
            "zzz/3.4/equipment.json": {"34300": {"en": TEXTS["sets"]["34300"] | {"desc2": "DEF +16%", "desc4": "x"}}},
            "zzz/3.4/weapon.json": {"14160": {}},
            "zzz/3.4/en/weapon/14160.json": {"talents": {r: {"desc": t} for r, t in DRAGONFIRE.items()}},
        }

        class Resp:
            def __init__(self, body):
                self.body, self.status = body, 200 if body is not None else 404

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            def raise_for_status(self):
                pass

            async def json(self, content_type=None):
                return self.body

        class Session:
            def get(self, url):
                return Resp(pages.get(url.split("static.nanoka.cc/", 1)[1]))

        with tempfile.TemporaryDirectory() as tmp:
            store = EffectiveStats(tmp)
            asyncio.run(store.refresh(Session()))
            self.assertEqual(store.zzz_texts["weapons"]["14160"]["5"], DRAGONFIRE["5"])
            self.assertEqual(store.zzz_texts["sets"]["34300"]["4"], "x")
            self.assertEqual(store.zzz_texts["agents"]["1601"]["passive"]["7"], [SUNBRINGER_CORE])
            self.assertEqual(EffectiveStats(tmp).zzz_texts, store.zzz_texts)  # saved


if __name__ == "__main__":
    unittest.main()
