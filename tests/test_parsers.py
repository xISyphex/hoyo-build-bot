"""Parser tests against Enka's real game data with hand-written API responses.

Run with:  python -m unittest discover tests
The game data is downloaded into ./data on first run (needs internet).
"""

from __future__ import annotations

import json
import os
import unittest
import urllib.request
from pathlib import Path

from bot import matching
from bot.assets import FILES, STORE_URL, URLS, Assets
from bot.games import genshin, starrail, zenless

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
CACHE = Path(os.environ.get("CACHE_DIR", ROOT / "data"))


def load_assets() -> Assets:
    for key, rel in FILES.items():
        path = CACHE / rel
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(URLS.get(key, STORE_URL + rel), timeout=30) as resp:
                path.write_bytes(resp.read())
    assets = Assets(CACHE)
    assets.load()
    return assets


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def stats(build) -> dict[str, str]:
    return {s.name: s.value for s in build.stats}


class AssetsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()

    def test_character_names_resolve_for_every_game(self):
        for game, expected in [("genshin", "Kamisato Ayaka"), ("hsr", "March 7th"), ("zzz", "Anby")]:
            with self.subTest(game=game):
                names = self.assets.character_names(game)
                self.assertIn(expected, names)
                self.assertGreater(len(names), 40)
                self.assertFalse([n for n in names if n.isdigit()], "unresolved hashes")


class GenshinTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()
        cls.profile = genshin.parse_profile(cls.assets, "618285856", fixture("genshin.json"))

    def test_profile(self):
        self.assertEqual(self.profile.nickname, "Algoinde")
        self.assertEqual([c.name for c in self.profile.characters], ["Kamisato Ayaka", "Traveler"])

    def test_ayaka_build(self):
        ayaka = self.profile.characters[0]
        self.assertEqual(ayaka.level, 90)
        self.assertEqual(ayaka.constellation, 2)
        self.assertEqual(ayaka.element, "Cryo")
        s = stats(ayaka)
        self.assertEqual(s["HP"], "18,524")
        self.assertEqual(s["CRIT Rate"], "45.3%")
        self.assertEqual(s["Cryo DMG Bonus"], "61.6%")
        self.assertEqual(ayaka.weapon.name, "Mistsplitter Reforged")
        self.assertEqual(ayaka.weapon.refinement, 1)
        self.assertEqual([t.value for t in ayaka.talents], ["9", "9", "13 ★"])
        self.assertEqual([g.slot for g in ayaka.gear], ["Flower", "Plume"])
        self.assertEqual(ayaka.gear[0].level, 20)
        self.assertEqual(ayaka.gear[0].main.value, "4,780")
        self.assertEqual(ayaka.gear[0].subs[0].value, "10.5%")
        self.assertEqual(ayaka.set_bonuses, ["2pc Blizzard Strayer"])

    def test_traveler_uses_element_variant(self):
        self.assertEqual(self.profile.characters[1].element, "Anemo")


class GenshinLiveTest(unittest.TestCase):
    """A real Enka response for UID 618285856 (fetched 2026-10-07, nickname anonymized)."""

    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()
        cls.profile = genshin.parse_profile(cls.assets, "618285856", fixture("genshin_live.json"))
        cls.by_name = {c.name: c for c in cls.profile.characters}

    def test_substat_rolls(self):
        # appendPropIdList holds one affix id per roll; the flower's has 8 for 4 substats.
        flower = self.by_name["Amber"].gear[0]
        self.assertEqual([(s.name, s.rolls) for s in flower.subs], [("DEF", 2), ("ATK%", 2), ("CRIT DMG", 3), ("EM", 1)])

    def test_profile(self):
        self.assertEqual(self.profile.nickname, "TestPlayer")
        self.assertEqual(self.profile.level, 57)
        self.assertEqual(list(self.by_name), ["Amber", "Bennett", "Ganyu", "Xingqiu"])
        self.assertEqual(self.profile.showcase_names, ["Amber", "Bennett", "Ganyu", "Xingqiu"])

    def test_amber(self):
        amber = self.by_name["Amber"]
        self.assertEqual((amber.level, amber.rarity, amber.element, amber.constellation), (90, 4, "Pyro", 6))
        s = stats(amber)
        self.assertEqual((s["HP"], s["ATK"], s["CRIT Rate"]), ("14,241", "2,367", "51.9%"))
        self.assertEqual(s["Physical DMG Bonus"], "108.3%")
        self.assertEqual([t.value for t in amber.talents], ["10", "13 ★", "13 ★"])
        self.assertEqual((amber.weapon.name, amber.weapon.refinement), ("Skyward Harp", 2))
        self.assertEqual([g.slot for g in amber.gear], ["Flower", "Plume", "Sands", "Goblet", "Circlet"])
        self.assertEqual(amber.set_bonuses, ["2pc Bloodstained Chivalry", "2pc Pale Flame"])
        self.assertEqual(len(amber.cons_icons), 6)
        self.assertEqual(amber.cons_icons[0], "https://enka.network/ui/UI_Talent_S_Ambor_01.png")

    def test_set_names_resolve_by_set_id(self):
        # The setNameTextMapHash in the response is missing from the store's
        # text map for these sets; the name has to come from relics.json.
        xingqiu = self.by_name["Xingqiu"]
        self.assertEqual(
            [g.set_name for g in xingqiu.gear],
            ["Emblem of Severed Fate", "Emblem of Severed Fate", "Wanderer's Troupe",
             "Tenacity of the Millelith", "Wanderer's Troupe"],
        )
        self.assertEqual(xingqiu.set_bonuses, ["2pc Emblem of Severed Fate", "2pc Wanderer's Troupe"])
        self.assertEqual(self.by_name["Ganyu"].gear[3].set_name, "Shimenawa's Reminiscence")

    def test_every_embed_fits_discord_limits(self):
        from bot.embeds import build_embed

        for build in self.profile.characters:
            with self.subTest(character=build.name):
                embed = build_embed(self.profile, build)
                self.assertLessEqual(len(embed), 6000)
                self.assertTrue(all(len(f.value) <= 1024 for f in embed.fields))


class StarRailTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()
        cls.profile = starrail.parse_profile(cls.assets, "800069903", fixture("hsr.json"))

    def test_bare_march_matches_in_game_base_stats(self):
        # March 7th, Lv. 80, nothing equipped: 1058 HP / 511 ATK / 573 DEF / 101 SPD in-game.
        march = self.profile.characters[0]
        self.assertEqual(march.name, "March 7th")
        s = stats(march)
        self.assertEqual((s["HP"], s["ATK"], s["DEF"], s["SPD"]), ("1,058", "511", "573", "101.0"))
        self.assertEqual(s["CRIT Rate"], "5.0%")
        self.assertEqual(s["Energy Regen Rate"], "100.0%")

    def test_relics_light_cone_and_eidolons(self):
        seele = self.profile.characters[1]
        self.assertEqual(seele.name, "Seele")
        self.assertEqual(seele.constellation, 1)
        self.assertEqual(seele.weapon.name, "In the Night")
        self.assertEqual(seele.gear[0].slot, "Head")
        self.assertEqual(seele.gear[0].main.value, "705")  # 5* HP head at +15
        s = stats(seele)
        # 5% base + 18% In the Night passive + one 2.6% substat roll
        self.assertEqual(s["CRIT Rate"], "25.6%")
        # 931 base + 1,058 light cone + 705.6 head
        self.assertEqual(s["HP"], "2,695")
        self.assertEqual(seele.gear[0].set_name, "Hunter of Glacial Forest")
        self.assertEqual(seele.set_bonuses, [])


class StarRailFlatPropsTest(unittest.TestCase):
    """Enka's documented response shape: rolled relic values in _flat.props, support characters flagged _assist."""

    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()
        cls.profile = starrail.parse_profile(cls.assets, "800069903", fixture("hsr_flat.json"))

    def test_support_duplicate_is_dropped(self):
        self.assertEqual([c.name for c in self.profile.characters], ["Seele", "March 7th"])

    def test_relic_values_come_from_flat_props(self):
        seele = self.profile.characters[0]
        head, feet = seele.gear
        self.assertEqual((head.slot, head.main.value), ("Head", "705"))
        self.assertEqual([(s.name, s.value) for s in head.subs], [("CRIT Rate", "3.2%"), ("SPD", "6.6")])
        # Relic id unknown to the store data: slot and set still come from the response.
        self.assertEqual((feet.slot, feet.set_name, feet.main.value), ("Feet", "Hunter of Glacial Forest", "25.0"))
        self.assertEqual(seele.set_bonuses, ["2pc Hunter of Glacial Forest"])
        s = stats(seele)
        self.assertEqual(s["SPD"], "146.6")  # 115 base + 6.6 + 25.032
        self.assertEqual(s["CRIT Rate"], "26.2%")  # 5% base + 18% In the Night + 3.24%


class StarRailLiveTest(unittest.TestCase):
    """A real Enka response (UID 800069903, fetched 2026-10-07, nickname anonymized)."""

    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()
        cls.data = fixture("hsr_live.json")
        cls.profile = starrail.parse_profile(cls.assets, "800069903", cls.data)
        cls.by_name = {c.name: c for c in cls.profile.characters}

    def test_substat_rolls(self):
        head = self.by_name["Castorice"].gear[0]
        self.assertEqual([s.rolls for s in head.subs], [1, 2, 3, 3])

    def test_eidolon_icons(self):
        icons = self.by_name["Castorice"].cons_icons
        self.assertEqual(len(icons), 6)
        self.assertTrue(icons[2].endswith("SkillIcon_1407_Ultra.png"))  # E3 and E5 use the skill icons they upgrade

    def test_profile(self):
        self.assertEqual((self.profile.nickname, self.profile.level), ("Player", 70))
        self.assertEqual(len(self.profile.characters), 8)

    def test_castorice_matches_enka_library(self):
        # Totals cross-checked with the `enka` PyPI package on the same response.
        c = self.by_name["Castorice"]
        s = stats(c)
        self.assertEqual((s["HP"], s["ATK"], s["DEF"], s["SPD"]), ("9,259", "1,595", "1,215", "89.7"))
        self.assertEqual((s["CRIT Rate"], s["Quantum DMG Boost"]), ("66.1%", "24.4%"))
        self.assertEqual(c.weapon.name, "Make Farewells More Beautiful")
        # Substats arrive as CriticalChance/CriticalDamage, without the "Base" suffix.
        self.assertEqual([x.name for x in c.gear[0].subs], ["HP%", "DEF%", "CRIT Rate", "CRIT DMG"])
        self.assertEqual(c.set_bonuses, ["4pc Poet of Mourning Collapse", "2pc Bone Collection's Serene Demesne"])

    def test_long_trace_ids(self):
        # Firefly's traces come as 11310xxx; her minor traces add 37.3% Break Effect.
        firefly = self.by_name["Firefly"]
        self.assertEqual(stats(firefly)["Break Effect"], "216.3%")
        self.assertEqual([t.value for t in firefly.talents], ["6", "10", "10", "10"])

    def test_character_missing_from_store_data(self):
        data = json.loads(json.dumps(self.data))
        data["detailInfo"]["avatarDetailList"][0]["avatarId"] = 9999
        unknown = starrail.parse_profile(self.assets, "800069903", data).characters[0]
        self.assertEqual(unknown.name, "Character 9999")
        self.assertIn("newer than the game data", unknown.notes[0])

    def test_every_embed_fits_discord_limits(self):
        from bot.embeds import build_embed

        for build in self.profile.characters:
            with self.subTest(character=build.name):
                embed = build_embed(self.profile, build)
                self.assertLessEqual(len(embed), 6000)
                self.assertTrue(all(len(f.value) <= 1024 for f in embed.fields))

class ZenlessTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()
        cls.profile = zenless.parse_profile(cls.assets, "1300003409", fixture("zzz.json"))

    def test_anby(self):
        anby = self.profile.characters[0]
        self.assertEqual(anby.name, "Anby")
        self.assertEqual(anby.element, "Electric")
        self.assertEqual(anby.weapon.name, "Steel Cushion")
        # Example from Enka's ZZZ docs: Steel Cushion Lv. 60, modification 5 -> 684 ATK / 24% ATK.
        self.assertEqual([(w.name, w.value) for w in anby.weapon.stats], [("ATK", "684"), ("CRIT Rate", "24.0%")])
        s = stats(anby)
        self.assertEqual(s["HP"], "9,590")  # 7,500 Lv. 60 base (matches in-game) + 2,090 disc
        self.assertEqual(s["Energy Regen"], "1.20")
        self.assertEqual(anby.gear[0].main.value, "2,090")  # docs example: 550 base HP disc at +14
        self.assertEqual((anby.gear[0].subs[0].name, anby.gear[0].subs[0].rolls), ("CRIT Rate", 3))
        self.assertEqual(anby.gear[0].subs[0].value, "7.2%")
        self.assertEqual(anby.talents[-1].value, "F")

    def test_yixuan(self):
        # SkillLevelList as a dict (the docs call it a dict), Rupture agent, new element.
        yixuan = self.profile.characters[1]
        self.assertEqual(yixuan.name, "Yixuan")
        self.assertEqual(yixuan.element, "Auric Ink")
        s = stats(yixuan)
        self.assertNotIn("Energy Regen", s)  # Rupture agents have no Energy Regen
        self.assertEqual(s["Wind DMG Bonus"], "30.0%")  # 750 * (1 + 15 * 0.2)
        self.assertEqual(yixuan.gear[0].main.name, "Wind DMG")
        self.assertEqual(dict((t.name, t.value) for t in yixuan.talents)["Basic"], "12 ★")

    def test_live_response(self):
        # Real Enka response (UID 1300003409, fetched 2026-10-07, nickname anonymized).
        profile = zenless.parse_profile(self.assets, "1300003409", fixture("zzz_live.json"))
        self.assertEqual(profile.nickname, "Proxy")
        self.assertEqual(profile.level, 52)
        self.assertEqual(profile.showcase_names, ["Anby", "Nicole", "Corin", "Miyabi", "Soldier 11", "Vivian"])
        miyabi = profile.characters[3]
        self.assertEqual(miyabi.element, "Frost")
        # Live discs use MainPropertyList; S-rank +15 main stats are fixed in-game values.
        self.assertEqual([g.main.value for g in miyabi.gear], ["2,200", "316", "184", "24.0%", "30.0%", "30.0%"])
        self.assertEqual((miyabi.gear[0].subs[0].name, miyabi.gear[0].subs[0].rolls), ("CRIT DMG", 4))
        self.assertEqual(miyabi.gear[0].subs[0].value, "19.2%")
        self.assertEqual(miyabi.set_bonuses, ["4pc Branch & Blade Song", "2pc Woodpecker Electro"])
        self.assertEqual(miyabi.weapon.name, "Fusion Compiler")

    def test_live_embeds_fit_discord_limits(self):
        from bot.embeds import build_embed

        profile = zenless.parse_profile(self.assets, "1300003409", fixture("zzz_live.json"))
        for build in profile.characters:
            with self.subTest(character=build.name):
                embed = build_embed(profile, build)
                self.assertLessEqual(len(embed), 6000)
                self.assertTrue(all(len(f.value) <= 1024 for f in embed.fields))

    @staticmethod
    def _agent(agent_id: int, subs=()) -> dict:
        """A Lv. 60 agent with the core skill at F and one HP disc (with these substats)."""
        disc = {"Id": 31041, "Level": 15, "MainPropertyList": [{"PropertyId": 11103, "PropertyValue": 550, "PropertyLevel": 1}],
                "RandomPropertyList": list(subs)}
        return {"Id": agent_id, "Level": 60, "PromotionLevel": 6, "TalentLevel": 0, "CoreSkillEnhancement": 6,
                "SkillLevelList": [], "EquippedList": [{"Slot": 1, "Equipment": disc}]}

    def test_armorer_crit_rate_from_crit_dmg(self):
        # Sunbringer's core passive: +0.35% initial CRIT Rate per 1% initial CRIT DMG (HoYoLAB and Enka's site count it).
        crit_dmg = {"PropertyId": 21103, "PropertyValue": 480, "PropertyLevel": 4}  # +19.2% CRIT DMG
        sunbringer = zenless.parse_character(self.assets, self._agent(1601, [crit_dmg]))
        self.assertEqual(sunbringer.name, "Sunbringer")
        s = stats(sunbringer)
        self.assertEqual(s["CRIT DMG"], "69.2%")
        self.assertEqual(s["CRIT Rate"], "58.0%")  # 5% base + 28.8% core F + floor(6920 * 0.35) = 24.22%
        # The specialty and element symbols: Armorer (new in 2.x) and Genesis Flare.
        self.assertEqual(sunbringer.path_icon, "https://enka.network/ui/zzz/IconArmorer.png")
        self.assertEqual(sunbringer.element_icon, "https://static.nanoka.cc/assets/zzz/IconGenesisFlare.webp")
        self.assertEqual(sunbringer.element, "Fire")
        # Other agents keep their CRIT Rate.
        ellen = stats(zenless.parse_character(self.assets, self._agent(1191, [crit_dmg])))
        self.assertEqual(ellen["CRIT Rate"], "19.4%")

    def test_ben_atk_from_def(self):
        from unittest import mock

        number = lambda s, k: int(s[k].replace(",", ""))
        ben = stats(zenless.parse_character(self.assets, self._agent(1121)))
        with mock.patch.object(zenless, "BEN_ATK_FROM_DEF", [0] * 7):
            plain = stats(zenless.parse_character(self.assets, self._agent(1121)))
        # His core passive at F: ATK + 80% of DEF, as in-game and on Enka's site.
        self.assertEqual(number(ben, "ATK") - number(plain, "ATK"), int(number(ben, "DEF") * 0.8))

    def test_every_specialty_gets_a_symbol(self):
        self.assertEqual(zenless.specialty_icon("SomethingNew"), "https://enka.network/ui/zzz/IconSomethingNew.png")
        self.assertIsNone(zenless.specialty_icon(None))
        from bot.card import mirror_url  # Enka missing it: the same name on Hakushin

        self.assertEqual(mirror_url(zenless.specialty_icon("Armorer")), "https://static.nanoka.cc/assets/zzz/IconArmorer.webp")

    def test_element_fallback(self):
        self.assertEqual(zenless._element(["ZhenZhenAssault", "Physics"]), "Physical")
        self.assertEqual(zenless._element(["Wind"]), "Wind")
        self.assertEqual(zenless._element(["Lumen"]), "Lumen")


class MatchingTest(unittest.TestCase):
    def test_find(self):
        names = ["Raiden Shogun", "Kamisato Ayaka", "Kamisato Ayato", "Hu Tao", "Zhu Yuan"]
        self.assertEqual(matching.find("raiden", names), "Raiden Shogun")
        self.assertEqual(matching.find("ei", names), "Raiden Shogun")
        self.assertEqual(matching.find("hutao", names), "Hu Tao")
        self.assertEqual(matching.find("Ayato", names), "Kamisato Ayato")
        self.assertEqual(matching.find("zhu", names), "Zhu Yuan")
        self.assertEqual(matching.find("ayaak", names), "Kamisato Ayaka")
        self.assertIsNone(matching.find("Furina", names))


if __name__ == "__main__":
    unittest.main()


class EmbedTest(unittest.TestCase):
    """Builds the Discord embed and command payloads (needs discord.py installed)."""

    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()
        cls.profile = genshin.parse_profile(cls.assets, "618285856", fixture("genshin.json"))

    def test_genshin_embed_fits_discord_limits(self):
        from bot.embeds import build_embed

        for build in self.profile.characters:
            with self.subTest(character=build.name):
                embed = build_embed(self.profile, build)
                self.assertLessEqual(len(embed), 6000)
                self.assertLessEqual(len(embed.fields), 25)
                self.assertTrue(all(len(f.value) <= 1024 for f in embed.fields))
        ayaka = build_embed(self.profile, self.profile.characters[0]).to_dict()
        self.assertEqual(ayaka["title"], "Kamisato Ayaka")
        self.assertEqual(ayaka["description"], "★★★★★ · Cryo · Lv. 90 · C2")
        names = [f["name"] for f in ayaka["fields"]]
        # Three even stat columns (one full row), all titled (an empty title shows as a blank row on phones),
        # no talents and no set bonus list, then the artifact pieces, and the weapon last.
        self.assertEqual(names[:4], ["Stats", "Stats", "Stats", "Flower"])
        left, right = (ayaka["fields"][i]["value"].count("\n") + 1 for i in (0, 1))
        self.assertIn(left - right, (0, 1))
        self.assertNotIn("Talents", names)
        self.assertEqual(names[-1], "Weapon")
        self.assertNotIn("Artifacts", names)
        self.assertIn("• HP **", ayaka["fields"][0]["value"])
        self.assertNotIn("```", ayaka["fields"][1]["value"])

    def test_slash_command_payload(self):
        import discord
        from discord import app_commands

        from bot.main import make_claim_command, make_command

        tree = app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
        tree.add_command(make_command("genshin"))
        tree.add_command(make_claim_command("genshin"))
        payload = tree.get_command("genshin").to_dict(tree)
        # Character first so the UID can be left out when the caller has claimed one.
        self.assertEqual([o["name"] for o in payload["options"]], ["character", "gear_from", "uid", "server"])
        self.assertEqual([c["value"] for c in payload["options"][3]["choices"]], ["America", "Europe", "Asia", "TW/HK/MO"])
        self.assertTrue(payload["options"][0]["autocomplete"])
        self.assertTrue(payload["options"][0]["required"])
        self.assertTrue(payload["options"][1]["autocomplete"])
        for option in payload["options"][1:]:
            self.assertFalse(option.get("required", False))
        for game in ("genshin", "hsr", "zzz"):
            for option in make_command(game).to_dict(tree)["options"]:
                self.assertLessEqual(len(option["description"]), 100)
        claim = tree.get_command("genshin-claim").to_dict(tree)
        self.assertEqual([o["name"] for o in claim["options"]], ["uid"])

    def test_autocomplete_suggests_every_character(self):
        import asyncio
        from types import SimpleNamespace

        from bot.main import make_command

        showcase = SimpleNamespace(characters=[SimpleNamespace(name="Furina")])
        bot = SimpleNamespace(
            claims=SimpleNamespace(get=lambda *a: None),
            links=SimpleNamespace(uids=lambda user: None),
            enka=SimpleNamespace(cached=lambda game, uid: showcase),
            hoyolab=SimpleNamespace(available=lambda game, uid: False),
            assets=self.assets,
        )
        interaction = SimpleNamespace(
            client=bot, user=SimpleNamespace(id=1), namespace=SimpleNamespace(uid="618285856"))
        complete = make_command("genshin")._params["character"].autocomplete

        def suggest(text):
            return [c.name for c in asyncio.run(complete(interaction, text))]

        # Characters off the showcase are offered too; the showcase comes first when nothing is typed yet.
        self.assertIn("Kamisato Ayaka", suggest("ayaka"))
        self.assertEqual(suggest("")[0], "Furina")
        self.assertEqual(len(suggest("")), 25)
        self.assertNotIn("{NICKNAME}", self.assets.character_names("hsr"))


class GearOrderTest(unittest.TestCase):
    """Star Rail and ZZZ: 4-piece set in the left two columns, 2-piece set in the right one."""

    def setUp(self):
        self.assets = load_assets()

    def _names(self, profile, name):
        from bot.embeds import build_embed

        build = next(c for c in profile.characters if c.name == name)
        return [f.name for f in build_embed(profile, build).fields if f.inline][3:]

    def test_star_rail_planar_ornaments_go_right(self):
        hsr = starrail.parse_profile(self.assets, "800069903", fixture("hsr_live.json"))
        self.assertEqual(
            self._names(hsr, "Castorice"), ["Head", "Hands", "Planar Sphere", "Body", "Feet", "Link Rope"]
        )

    def test_zzz_two_piece_discs_go_right(self):
        zzz = zenless.parse_profile(self.assets, "1300003409", fixture("zzz_live.json"))
        self.assertEqual(
            [n.split(" +")[0] for n in self._names(zzz, "Miyabi")],
            ["Disc 1", "Disc 2", "Disc 5", "Disc 3", "Disc 4", "Disc 6"],
        )
        # Without a clean 4 + 2 split (here 5 + 1), discs keep their order.
        self.assertEqual(
            [n.split(" +")[0] for n in self._names(zzz, "Soldier 11")], [f"Disc {i}" for i in range(1, 7)]
        )


class ShortStatNameTest(unittest.TestCase):
    def test_long_names_are_shortened(self):
        from bot.embeds import _name
        from bot.models import Stat

        for long, short in [
            ("Energy Regen Rate", "Energy Reg."), ("Energy Recharge", "Energy Reg."), ("ER", "Energy Reg."),
            ("ER%", "Energy Reg.%"), ("Break Effect", "Break Eff."),
            ("Effect Hit Rate", "EHR"), ("Anomaly Proficiency", "AP"), ("Elemental Mastery", "EM"),
            ("Quantum DMG Boost", "Quantum DMG"), ("Physical DMG Bonus", "Physical DMG"),
            ("Outgoing Healing", "Healing"), ("CRIT Rate", "CRIT Rate"),
        ]:
            self.assertEqual(_name(Stat(long, "1")), short)


class StarRailResFallbackTest(unittest.TestCase):
    """Characters newer than Enka's store get their data from StarRailRes instead."""

    def test_starrailres_data_gives_the_same_stats_as_the_store(self):
        assets = load_assets()
        data = fixture("hsr_live.json")
        before = {b.name: b.stats for b in starrail.parse_profile(assets, "800069903", data).characters}
        # Forget everything the store knows about these characters, light cones and sets.
        meta = assets.data["hsr_meta"]
        for info in data["detailInfo"]["avatarDetailList"]:
            cid = str(info["avatarId"])
            assets.data["hsr_characters"].pop(cid)
            meta["avatar"].pop(cid)
            for pid in [p for p in meta["tree"] if p.startswith((cid, "1" + cid))]:
                meta["tree"].pop(pid)
            if info.get("equipment"):
                tid = str(info["equipment"]["tid"])
                assets.data["hsr_weapons"].pop(tid, None)
                meta["equipment"].pop(tid, None)
                meta["equipmentSkill"].pop(tid, None)
        meta["relic"]["setSkill"].clear()
        assets._fill_hsr_gaps()
        after = starrail.parse_profile(assets, "800069903", data).characters
        self.assertEqual({b.name: b.stats for b in after}, before)

    def test_new_character_gets_a_name(self):
        assets = load_assets()
        data = fixture("hsr_live.json")
        data["detailInfo"]["avatarDetailList"][0]["avatarId"] = 1504  # Ashveil, not in Enka's store
        ashveil = starrail.parse_profile(assets, "800069903", data).characters[0]
        self.assertEqual((ashveil.name, ashveil.element), ("Ashveil", "Lightning"))
        self.assertNotEqual(stats(ashveil)["HP"], "0")
        self.assertIn("Ashveil", assets.character_names("hsr"))

    def test_a_path_newer_than_the_table_keeps_its_symbol(self):
        assets = load_assets()
        data = fixture("hsr_live.json")
        cid = str(data["detailInfo"]["avatarDetailList"][0]["avatarId"])
        assets.data["hsr_characters"][cid] = {**assets.data["hsr_characters"][cid], "AvatarBaseType": "Elation"}
        build = starrail.parse_profile(assets, "800069903", data).characters[0]
        self.assertEqual(build.path_icon, starrail.SRR_PATH_ICONS + "Elation.png")
        assets.data["hsr_characters"][cid]["AvatarBaseType"] = "Brandnew"  # not in PATH_ICONS yet: its own name
        build = starrail.parse_profile(assets, "800069903", data).characters[0]
        self.assertEqual(build.path_icon, starrail.SRR_PATH_ICONS + "Brandnew.png")


class OutfitTest(unittest.TestCase):
    def test_genshin_costume_icon_and_art(self):
        from bot.games import genshin as gi
        build = gi.parse_character(load_assets(), {"avatarId": 10000002, "costumeId": 200201, "propMap": {"4001": {"val": 90}}})
        self.assertEqual(build.outfit_icon, "https://enka.network/ui/UI_AvatarIcon_AyakaCostumeFruhling.png")
        self.assertEqual(build.art_url, "https://enka.network/ui/UI_Costume_AyakaCostumeFruhling.png")
        plain = gi.parse_character(load_assets(), {"avatarId": 10000002, "propMap": {"4001": {"val": 90}}})
        self.assertIsNone(plain.outfit_icon)

    def test_zzz_skin_pictures(self):
        from bot.games import zenless as zz
        build = zz.parse_character(load_assets(), {"Id": 1031, "Level": 60, "SkinId": 3110311})
        self.assertEqual(build.art_url, "https://enka.network/ui/zzz/IconRole12_01.png")
        self.assertEqual(build.icon_url, "https://enka.network/ui/zzz/IconRoleCircle12_01.png")
