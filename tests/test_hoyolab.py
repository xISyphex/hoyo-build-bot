"""HoYoLAB characters as build cards, from responses shaped like the Battle Chronicle API (run through genshin.py)."""

from __future__ import annotations

import asyncio
import copy
import os
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import genshin

from bot.assets import Assets
from bot.card import draw_card
from bot.hoyolab import NOTE, HoyolabClient, HoyolabError, genshin_build, starrail_build, zzz_build
import json

from bot.enka import EnkaClient, EnkaError
from bot.games import zenless
from bot.hoyolab_links import LinkStore, cookie_string, games_of, load_key
from bot.main import hoyolab_first, pick, with_hoyolab
from bot.models import CharacterBuild, PlayerProfile


def _prop(t, name, filter_name=None):
    return {"property_type": t, "name": name, "icon": "", "filter_name": filter_name or name}


GI_PROPS = {
    "2000": _prop(2000, "Max HP"), "2001": _prop(2001, "ATK"), "2002": _prop(2002, "DEF"),
    "28": _prop(28, "Elemental Mastery"), "20": _prop(20, "CRIT Rate"), "22": _prop(22, "CRIT DMG"),
    "23": _prop(23, "Energy Recharge"), "42": _prop(42, "Hydro DMG Bonus"), "26": _prop(26, "Healing Bonus"),
    "2": _prop(2, "HP"), "4": _prop(4, "Base ATK"), "5": _prop(5, "ATK"), "3": _prop(3, "HP"),
}


def _val(t, final, base="", add=""):
    return {"property_type": t, "base": base, "add": add, "final": final}


def _relic(pos, set_name, main, subs):
    return {
        "id": 80000 + pos, "icon": f"https://example.invalid/relic{pos}.png", "name": f"Piece {pos}",
        "pos_name": "", "pos": pos, "rarity": 5, "level": 20,
        "set": {"id": 1, "name": set_name, "affixes": []},
        "main_property": {"property_type": main[0], "value": main[1], "times": 0},
        "sub_property_list": [{"property_type": t, "value": v, "times": n} for t, v, n in subs],
    }


GENSHIN = {
    "list": [{
        "base": {"id": 10000089, "icon": "https://example.invalid/genshin/UI_AvatarIcon_Furina.png", "name": "Furina", "element": "Hydro", "fetter": 10, "level": 90,
                 "rarity": 5, "actived_constellation_num": 2, "image": "", "is_chosen": False, "weapon_type": 1,
                 "weapon": {}},
        "weapon": {"id": 11513, "icon": "https://example.invalid/sword.png", "name": "Splendor of Tranquil Waters",
                   "rarity": 5, "level": 90, "type": 1, "affix_level": 1, "promote_level": 6, "desc": "",
                   "main_property": _val(4, "542"), "sub_property": _val(22, "88.2%")},
        "relics": [
            _relic(1, "Golden Troupe", (2, "4780"), [(20, "10.5%", 3), (22, "14.0%", 1), (5, "19", 0), (28, "21", 0)]),
            _relic(2, "Golden Troupe", (5, "311"), [(20, "3.9%", 1)]),
            _relic(3, "Golden Troupe", (3, "46.6%"), []),
            _relic(4, "Golden Troupe", (3, "46.6%"), []),
            _relic(5, "Marechaussee Hunter", (22, "62.2%"), []),
        ],
        "constellations": [], "costumes": [],
        "skills": [
            {"skill_id": 1, "skill_type": 1, "name": "Normal", "level": 6, "desc": "", "skill_affix_list": [], "icon": "", "is_unlock": True},
            {"skill_id": 2, "skill_type": 1, "name": "Skill", "level": 10, "desc": "", "skill_affix_list": [], "icon": "", "is_unlock": True},
            {"skill_id": 3, "skill_type": 2, "name": "Passive", "level": 1, "desc": "", "skill_affix_list": [], "icon": "", "is_unlock": True},
            {"skill_id": 4, "skill_type": 1, "name": "Burst", "level": 9, "desc": "", "skill_affix_list": [], "icon": "", "is_unlock": True},
        ],
        "selected_properties": [_val(20, "75.3%"), _val(22, "201.2%")],
        "base_properties": [_val(2000, "38,421"), _val(2001, "1,105"), _val(2002, "780")],
        "extra_properties": [_val(28, "63"), _val(23, "140.2%"), _val(26, "0%")],
        "element_properties": [_val(42, "28.0%")],
    }],
    "property_map": GI_PROPS, "relic_property_options": {}, "relic_wiki": {}, "weapon_wiki": {}, "avatar_wiki": {},
}


def _sr_info(t, name, relic_name=None):
    return {"property_type": t, "name": name, "icon": "", "property_name_relic": relic_name or name,
            "property_name_filter": name}


SR_INFO = {"12": _sr_info(12, "Outgoing Healing Boost"), "1": _sr_info(1, "HP"), "27": _sr_info(27, "HP"), "5": _sr_info(5, "CRIT Rate"),
           "6": _sr_info(6, "CRIT DMG"), "7": _sr_info(7, "SPD"), "9": _sr_info(9, "Energy Regeneration Rate")}


def _sr_relic(pos, rid, detailed):
    relic = {"id": rid, "pos": pos, "rarity": 5, "level": 15, "name": f"Piece {pos}", "desc": "",
             "icon": "", "wiki": ""}
    if detailed:
        relic["main_property"] = {"property_type": 1, "value": "705", "times": 0}
        relic["properties"] = [{"property_type": 5, "value": "6.4%", "times": 2},
                               {"property_type": 27, "value": "4.3%", "times": 1}]
    else:
        relic["main_property"] = None
        relic["properties"] = []
    return relic


def _starrail(detailed):
    char = {
        "id": 1212, "element": "ice", "rarity": 5, "icon": "", "name": "Jingliu", "level": 80, "rank": 2,
        "image": "", "figure_path": "", "base_type": 1, "ranks": [],
        "equip": {"id": 23014, "level": 80, "rank": 1, "name": "I Shall Be My Own Sword", "desc": "", "icon": "",
                  "rarity": 5},
        "relics": [_sr_relic(1, 61041, detailed), _sr_relic(2, 61042, detailed)],
        "ornaments": [_sr_relic(5, 63045, detailed)],
    }
    char["properties"] = []  # other players: HoYoLAB sends empty lists
    if detailed:
        char["properties"] = [
            {"property_type": 1, "base": "", "add": "", "final": "4,302"},
            {"property_type": 7, "base": "", "add": "", "final": "134.0"},
            {"property_type": 5, "base": "", "add": "", "final": "72.4%"},
            {"property_type": 9, "base": "", "add": "", "final": "100.0%"},
            {"property_type": 12, "base": "", "add": "", "final": "0.0%"},
        ]
        char["skills"] = [
            {"point_id": "1", "point_type": 2, "item_url": "", "level": 6, "is_activated": True, "is_rank_work": False,
             "pre_point": "0", "anchor": "Point01", "remake": "", "skill_stages": []},
            {"point_id": "2", "point_type": 2, "item_url": "", "level": 12, "is_activated": True, "is_rank_work": True,
             "pre_point": "0", "anchor": "Point03", "remake": "", "skill_stages": []},
        ]
        char["servant_detail"] = None
    return {
        "avatar_list": [char], "equip_wiki": {}, "relic_wiki": {}, "property_info": SR_INFO,
        "recommend_property": {"1212": {"recommend_relic_properties": [], "custom_relic_properties": [],
                                        "is_custom_property_valid": False}},
        "relic_properties": [],
    }


def _zzz_prop(pid, name, base, final=None):
    return {"property_name": name, "property_id": pid, "base": base, "add": "", "final": final if final is not None else base}


ZZZ = {
    "id": 1191, "element_type": 201, "rarity": "S", "name_mi18n": "Ellen", "full_name_mi18n": "Ellen Joe",
    "avatar_profession": 1, "group_icon_path": "", "hollow_icon_path": "", "role_square_url": "",
    "camp_name_mi18n": "", "level": 60, "rank": 1, "role_vertical_painting_url": "",
    "properties": [_zzz_prop(1, "HP", "7,673"), _zzz_prop(2, "ATK", "2,965"), _zzz_prop(5, "CRIT Rate", "", "68.2%")],
    "equip": [{
        "id": 31441, "level": 15, "name": "Woodpecker Electro [1]", "icon": "", "rarity": "S", "equipment_type": 1,
        "main_properties": [_zzz_prop(11103, "HP", "2,200")],
        "properties": [_zzz_prop(20103, "CRIT Rate", "7.2%"), _zzz_prop(12102, "ATK", "6%"), _zzz_prop(23203, "PEN", "9")],
        "equip_suit": {"suit_id": 314, "name": "Woodpecker Electro", "own": 4, "desc1": "", "desc2": ""},
    }],
    "weapon": {"id": 14119, "level": 60, "name": "Deep Sea Visitor", "icon": "", "star": 1, "rarity": "S",
               "properties": [_zzz_prop(20103, "CRIT Rate", "24%")], "main_properties": [_zzz_prop(12101, "Base ATK", "713")],
               "talent_title": "", "talent_content": "", "profession": 1},
    "skills": [{"level": 12, "skill_type": 0, "items": []}, {"level": 7, "skill_type": 5, "items": []}],
    "ranks": [],
    "skill_awaken": {"has_awaken_system": False, "awaken_level": 0, "awaken_max_level": 0, "skill_awaken_items": []},
}


class HoyolabBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = Assets("data")
        cls.assets.load()

    def test_genshin(self):
        data = genshin.models.GenshinDetailCharacters(**GENSHIN)
        build = genshin_build(self.assets, data.characters[0])
        stats = {s.name: s.value for s in build.stats}
        self.assertEqual(build.name, "Furina")
        self.assertEqual((build.level, build.constellation), (90, 2))
        self.assertEqual(stats["HP"], "38,421")
        self.assertEqual(stats["CRIT DMG"], "201.2%")
        self.assertEqual(stats["Hydro DMG Bonus"], "28.0%")
        self.assertNotIn("Healing Bonus", stats)  # 0% is left out, as on Enka cards
        self.assertEqual([t.value for t in build.talents], ["6", "10", "9"])  # passives skipped
        self.assertEqual(build.weapon.stats[1].name, "CRIT DMG")
        flower = build.gear[0]
        self.assertEqual((flower.slot, flower.main.name, flower.main.value), ("Flower", "HP", "4,780"))
        self.assertEqual([(s.name, s.value, s.rolls) for s in flower.subs[:3]],
                         [("CRIT Rate", "10.5%", 4), ("CRIT DMG", "14.0%", 2), ("ATK", "19", 1)])
        self.assertEqual(build.gear[2].main.name, "HP%")
        self.assertEqual(build.set_bonuses, ["4pc Golden Troupe"])
        self.assertEqual(build.notes, [NOTE])
        self.assertTrue(build.art_url)  # same art as the Enka cards

    def test_starrail_with_details(self):
        data = genshin.models.StarRailDetailCharacterResponse(**_starrail(True))
        build = starrail_build(self.assets, data.avatar_list[0])
        stats = {s.name: s.value for s in build.stats}
        self.assertEqual(build.name, "Jingliu")
        self.assertEqual(build.constellation, 2)
        # 0% Outgoing Healing is left out
        self.assertEqual(stats, {"HP": "4,302", "SPD": "134", "CRIT Rate": "72.4%", "Energy Regen Rate": "100.0%"})
        self.assertEqual([(t.name, t.value) for t in build.talents], [("Basic ATK", "6"), ("Ultimate", "12")])
        self.assertEqual(build.weapon.name, "I Shall Be My Own Sword")
        head = build.gear[0]
        self.assertEqual((head.slot, head.main.name, head.main.value), ("Head", "HP", "705"))
        self.assertEqual([(s.name, s.value) for s in head.subs], [("CRIT Rate", "6.4%"), ("HP%", "4.3%")])
        self.assertEqual(build.gear[-1].slot, "Planar Sphere")

    def test_starrail_without_details(self):
        # Other players' relics come without stats; genshin.py's detailed model can't read that.
        with self.assertRaises(Exception):
            genshin.models.StarRailDetailCharacterResponse(**_starrail(False))
        data = genshin.models.StarRailSimpleCharacterResponse(**_starrail(False))
        build = starrail_build(self.assets, data.avatar_list[0])
        self.assertEqual(build.stats, [])
        self.assertEqual(len(build.gear), 3)
        self.assertEqual((build.gear[0].main.name, build.gear[0].main.value), ("Head", "+15"))
        self.assertIn("doesn't share", build.notes[-1])

    def test_zzz(self):
        build = zzz_build(self.assets, genshin.models.ZZZFullAgent(**ZZZ))
        # HoYoLAB gives only totals, so rolls come from the value: 7.2% CRIT Rate is 3 rolls of 2.4%.
        self.assertEqual([(s.name, s.rolls) for s in build.gear[0].subs], [("CRIT Rate", 3), ("ATK%", 2), ("PEN", 1)])
        self.assertEqual(build.name, "Ellen")
        self.assertEqual((build.level, build.constellation), (60, 1))
        self.assertEqual({s.name: s.value for s in build.stats}["CRIT Rate"], "68.2%")
        disc = build.gear[0]
        self.assertEqual((disc.slot, disc.set_name, disc.main.name, disc.main.value),
                         ("Disc 1", "Woodpecker Electro", "HP", "2,200"))
        self.assertEqual([(s.name, s.value) for s in disc.subs], [("CRIT Rate", "7.2%"), ("ATK%", "6.0%"), ("PEN", "9")])
        self.assertEqual([(s.name, s.value) for s in build.weapon.stats], [("ATK", "713"), ("CRIT Rate", "24.0%")])
        self.assertEqual([(t.name, t.value) for t in build.talents], [("Basic", "12"), ("Core", "F")])

    def test_zzz_armorer_gets_sharp_dmg(self):
        # HoYoLAB's list may leave Sharp DMG out (it is 0% on the agent screen): an Armorer gets it after Laceration DMG
        props = [*ZZZ["properties"], _zzz_prop(213, "Laceration DMG", "", "150.0%"),
                 _zzz_prop(324, "Automatic Sharpness Accumulation", "", "1.50")]
        sunbringer = {**ZZZ, "id": 1601, "name_mi18n": "Sunbringer", "full_name_mi18n": "Sunbringer", "avatar_profession": 7,
                      "properties": props}
        names = [s.name for s in zzz_build(self.assets, genshin.models.ZZZFullAgent(**sunbringer)).stats]
        self.assertEqual(names[-5:-2], ["Laceration DMG", "Sharp DMG Bonus", "Automatic Sharpness Accumulation"])
        # one HoYoLAB sends is kept as it is, and Ellen gets none
        sent = {**sunbringer, "properties": [*props, _zzz_prop(326, "Sharp DMG Bonus", "", "5.0%")]}
        stats = {s.name: s.value for s in zzz_build(self.assets, genshin.models.ZZZFullAgent(**sent)).stats}
        self.assertEqual(stats["Sharp DMG Bonus"], "5.0%")
        self.assertNotIn("Sharp DMG Bonus", [s.name for s in zzz_build(self.assets, genshin.models.ZZZFullAgent(**ZZZ)).stats])

    def test_zzz_res_pen_rows(self):
        # HoYoLAB has no RES PEN property: both rows are added at 0%, after PEN when it is listed
        props = [*ZZZ["properties"], _zzz_prop(232, "PEN", "", "18"), _zzz_prop(305, "Energy Regen", "", "1.20")]
        names = [(s.name, s.value) for s in zzz_build(self.assets, genshin.models.ZZZFullAgent(**{**ZZZ, "properties": props})).stats]
        self.assertEqual(names[-4:], [("PEN", "18"), ("All-Attribute RES PEN", "0.0%"), ("Ice RES PEN", "0.0%"),
                                      ("Energy Regen", "1.20")])

    def test_zzz_agents_can_swap_gear(self):
        """HoYoLAB's agents are rebuilt as showcase entries, so gear_from works with them in both directions."""
        from bot import borrow
        from bot.games import zenless
        from tests.test_parsers import fixture
        ellen = zzz_build(self.assets, genshin.models.ZZZFullAgent(**ZZZ))
        self.assertTrue(borrow.can_borrow(ellen))
        again = zenless.parse_character(self.assets, ellen.raw)  # the entry reads back as the same gear
        self.assertEqual([(s.name, s.value, s.rolls) for s in again.gear[0].subs],
                         [(s.name, s.value, s.rolls) for s in ellen.gear[0].subs])
        self.assertEqual(again.gear[0].main.value, "2,200")
        self.assertEqual([(s.name, s.value) for s in again.weapon.stats], [("ATK", "713"), ("CRIT Rate", "24.0%")])
        showcase = zenless.parse_profile(self.assets, "1", fixture("zzz_live.json")).characters[0]
        worn = borrow.borrow(self.assets, ellen, showcase)
        self.assertEqual((worn.name, worn.level, worn.weapon.name, len(worn.gear)),
                         ("Ellen", 60, showcase.weapon.name, len(showcase.gear)))
        lent = borrow.borrow(self.assets, showcase, ellen)
        self.assertEqual((lent.name, lent.weapon.name, lent.gear[0].main.value), (showcase.name, "Deep Sea Visitor", "2,200"))

    def _all(self):
        return [
            genshin_build(self.assets, genshin.models.GenshinDetailCharacters(**GENSHIN).characters[0]),
            starrail_build(self.assets, genshin.models.StarRailDetailCharacterResponse(**_starrail(True)).avatar_list[0]),
            starrail_build(self.assets, genshin.models.StarRailSimpleCharacterResponse(**_starrail(False)).avatar_list[0]),
            zzz_build(self.assets, genshin.models.ZZZFullAgent(**ZZZ)),
        ]

    def test_cards_draw(self):
        for build in self._all():
            with self.subTest(build.game):
                self.assertEqual(build.source, "hoyolab")
                self.assertTrue(draw_card(build, {}, uid="618285856").startswith(b"\x89PNG"))

    def test_showcase_wins_and_hoyolab_fills_in(self):
        furina = self._all()[0]
        showcase = genshin_build(self.assets, genshin.models.GenshinDetailCharacters(**GENSHIN).characters[0])
        showcase.source, showcase.character_id = "enka", furina.character_id
        profile = PlayerProfile("genshin", "618285856", "Someone", 60, [showcase], 60, "")
        self.assertEqual(with_hoyolab(profile, [furina]).characters, [showcase])  # no duplicate
        bot = type("Bot", (), {"assets": self.assets})()
        empty = PlayerProfile("genshin", "618285856", "Someone", 60, [], 60, "")
        merged = with_hoyolab(empty, [furina])
        self.assertEqual(pick(bot, "genshin", merged, "furina"), "Furina")
        # A name that isn't in the profile isn't matched to a similar one that is.
        self.assertIsNone(pick(bot, "genshin", merged, "Fischl"))


def _build(name: str, cid: str, source: str = "enka", raw: dict | None = None, game: str = "genshin") -> CharacterBuild:
    build = CharacterBuild(game, cid, name, 90, 5, "Hydro", 0, None, [], [], None, [], [], source=source)
    build.raw = raw or {}
    return build


class LinkedFirstTest(unittest.TestCase):
    """A UID its owner linked with /hoyolab link reads HoYoLAB first; anyone else's reads the showcase first."""

    UID = "800069903"

    def setUp(self):
        self.showcase = PlayerProfile("genshin", self.UID, "Someone", 60,
                                      [_build("Furina", "10000089", raw={"avatarId": 10000089}), _build("Nahida", "10000073")],
                                      60, "")
        self.hoyolab = [_build("Furina", "10000089", "hoyolab"), _build("Xiangling", "10000023", "hoyolab")]

    def test_hoyolab_builds_replace_the_showcase_ones(self):
        merged = hoyolab_first(self.showcase, self.hoyolab)
        self.assertEqual([(c.name, c.source) for c in merged.characters],
                         [("Furina", "hoyolab"), ("Nahida", "enka"), ("Xiangling", "hoyolab")])
        # The showcase entry rides along, so gear_from still works.
        self.assertEqual(merged.characters[0].raw, {"avatarId": 10000089})
        self.assertEqual(self.hoyolab[0].raw, {})  # the cached HoYoLAB build itself is left alone

    def _run(self, linked: bool, hoyolab_result):
        from unittest import mock

        from bot.main import make_command

        enka_calls, hoyolab_calls, shown, sent = [], [], [], []

        async def enka_fetch(game, uid):
            enka_calls.append(uid)
            return self.showcase

        async def hoyolab_fetch(game, uid):
            hoyolab_calls.append(uid)
            if isinstance(hoyolab_result, Exception):
                raise hoyolab_result
            return hoyolab_result

        async def render(bot, profile, build, donor=None):
            shown.append(build)
            return {"content": None, "embed": None}

        async def defer(**kwargs):
            pass

        async def send(*args, **kwargs):
            sent.append(kwargs.get("content") or (args[0] if args else None))

        bot = SimpleNamespace(
            claims=SimpleNamespace(get=lambda *a: None), links=None, access=SimpleNamespace(is_owner=lambda user: True),
            enka=SimpleNamespace(fetch=enka_fetch),
            hoyolab=SimpleNamespace(available=lambda game, uid: True, linked=lambda game, uid: linked,
                                    fetch=hoyolab_fetch, cached=lambda game, uid: None),
            unreleased=SimpleNamespace(build=lambda *a: None), assets=Assets("data"))
        bot.assets.load()
        interaction = SimpleNamespace(client=bot, user=SimpleNamespace(id=1),
                                      response=SimpleNamespace(defer=defer), followup=SimpleNamespace(send=send))
        with mock.patch("bot.main.render", render):
            asyncio.run(make_command("genshin").callback(interaction, "Furina", None, self.UID, None))
        return enka_calls, hoyolab_calls, shown, sent

    def test_linked_uid_shows_hoyolab_data(self):
        enka, hoyolab, shown, sent = self._run(True, self.hoyolab)
        self.assertEqual((enka, hoyolab), ([self.UID], [self.UID]))
        self.assertEqual(shown[0].source, "hoyolab")
        self.assertEqual(sent, [None])

    def test_linked_uid_falls_back_to_the_showcase(self):
        expired = HoyolabError("Their HoYoLAB link has expired. They can run `/hoyolab link` again.")
        enka, hoyolab, shown, sent = self._run(True, expired)
        self.assertEqual(len(hoyolab), 1)  # not asked a second time
        self.assertEqual(shown[0].source, "enka")
        self.assertIn("link has expired", sent[0])

    def test_unlinked_uid_reads_the_showcase_first(self):  # e.g. read with the server's own HoYoLAB login
        enka, hoyolab, shown, sent = self._run(False, self.hoyolab)
        self.assertEqual((enka, hoyolab), ([self.UID], []))
        self.assertEqual(shown[0].source, "enka")


class UnlinkedShowcaseTest(unittest.TestCase):
    """/zzz (and /genshin, /hsr) for a UID nobody linked: the Enka showcase's characters always show. HoYoLAB read with
    the bot's own login (HOYOLAB_COOKIES) may only add characters: for other players it often has none or only some."""

    UID = "1300003409"  # the public ZZZ sample (tests/fixtures/zzz_live.json)

    def setUp(self):
        self.assets = Assets("data")
        self.assets.load()
        self.data = json.loads((Path(__file__).parent / "fixtures" / "zzz_live.json").read_text(encoding="utf-8"))
        self.enka = EnkaClient(None, self.assets)
        self.answers = []  # what Enka.Network answers, in order: a response or an EnkaError

        async def get(path):
            answer = self.answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return copy.deepcopy(answer)

        self.enka._get = get
        # what the bot's own HoYoLAB login sees of this player: someone else, not Vivian
        self.bot_login = [_build("Ellen", "1191", "hoyolab", game="zzz")]
        self.data_refreshed = -3600.0  # the bot's _banner_refresh, kept from one lookup to the next

    def _run(self, character, hoyolab=None, cached=None):
        from unittest import mock

        from bot.main import make_command

        shown, sent = [], []
        hoyolab = self.bot_login if hoyolab is None else hoyolab

        async def hoyolab_fetch(game, uid):
            if isinstance(hoyolab, Exception):
                raise hoyolab
            return hoyolab

        async def render(bot, profile, build, donor=None):
            shown.append(build)
            return {"content": None}

        async def defer(**kwargs):
            pass

        async def send(*args, **kwargs):
            sent.append(kwargs.get("content") or (args[0] if args else None))

        bot = SimpleNamespace(
            claims=SimpleNamespace(get=lambda *a: self.UID), links=None, access=SimpleNamespace(is_owner=lambda u: True),
            enka=self.enka, assets=self.assets, session=None, _banner_refresh=self.data_refreshed,
            hoyolab=SimpleNamespace(available=lambda game, uid: True, linked=lambda game, uid: False,
                                    fetch=hoyolab_fetch, cached=lambda game, uid: cached),
            unreleased=SimpleNamespace(build=lambda *a: None))
        interaction = SimpleNamespace(client=bot, user=SimpleNamespace(id=1),
                                      response=SimpleNamespace(defer=defer), followup=SimpleNamespace(send=send))
        with mock.patch("bot.main.render", render):
            asyncio.run(make_command("zzz").callback(interaction, character, None, None, None))
        self.data_refreshed = bot._banner_refresh
        return shown, sent

    def test_the_bot_login_only_adds_characters(self):
        for cached in (None, self.bot_login):
            self.enka._cache.clear()
            self.answers = [self.data]
            shown, sent = self._run("Vivian", cached=cached)
            self.assertEqual([(b.name, b.source) for b in shown], [("Vivian", "enka")])
        self.answers = [self.data]
        self.enka._cache.clear()
        shown, _ = self._run("Ellen")  # off the showcase: from the bot's login
        self.assertEqual([(b.name, b.source) for b in shown], [("Ellen", "hoyolab")])

    def test_enka_failing_uses_the_last_showcase(self):
        # Before: a timeout made the lookup use only what the bot's login sees, which had no Vivian.
        self.answers = [self.data]
        asyncio.run(self.enka.fetch("zzz", self.UID))
        self.enka._cache.clear()  # the showcase's ttl is over
        self.answers = [EnkaError("Couldn't reach Enka.Network. Try again in a moment.")]
        shown, sent = self._run("Vivian", hoyolab=HoyolabError("Their HoYoLAB Battle Chronicle is private."))
        self.assertEqual([(b.name, b.source) for b in shown], [("Vivian", "enka")])
        self.assertIn("Enka.Network didn't answer just now", sent[0])

    def test_enka_failing_without_a_saved_showcase_still_reports_it(self):
        self.answers = [EnkaError("Couldn't reach Enka.Network. Try again in a moment.")]
        shown, sent = self._run("Vivian")
        self.assertEqual(shown, [])
        self.assertEqual(sent, ["Couldn't reach Enka.Network. Try again in a moment."])

    def test_a_new_agent_on_the_showcase_reads_the_game_data_again(self):
        # Before: an agent the bot's game data didn't know yet was "Agent 1331", so "Vivian" wasn't found and the
        # reply named only HoYoLAB.
        avatars = self.assets.data["zzz_avatars"]
        vivian = avatars.pop("1331")
        refreshed = []

        async def refresh(session):
            refreshed.append(1)
            avatars["1331"] = vivian

        self.assets.refresh = refresh
        self.answers = [self.data]
        shown, sent = self._run("Vivian")
        self.assertEqual(refreshed, [1])
        self.assertEqual([(b.name, b.source) for b in shown], [("Vivian", "enka")])
        self.assertEqual(sent, [None])
        self.assertEqual([c.name for c in self.enka.cached("zzz", self.UID).characters][-1], "Vivian")
        # at most once an hour
        avatars.pop("1331")
        self.enka._cache.clear()
        self.answers = [self.data]
        self._run("Vivian")
        self.assertEqual(refreshed, [1])

    def test_one_unreadable_entry_keeps_the_rest_of_the_showcase(self):
        data = copy.deepcopy(self.data)
        data["PlayerInfo"]["ShowcaseDetail"]["AvatarList"][0]["Level"] = "broken"
        profile = zenless.parse_profile(self.assets, self.UID, data)
        self.assertEqual([c.name for c in profile.characters], ["Nicole", "Corin", "Miyabi", "Soldier 11", "Vivian"])


class HoyolabClientTest(unittest.TestCase):
    def setUp(self):
        self.client = HoyolabClient("ltuid_v2=1; ltoken_v2=v2_x; ltmid_v2=y", Assets("data"))
        self.client.assets.load()
        self.calls = 0

    def _answer(self, result):
        async def call(uid, **kwargs):
            self.calls += 1
            if isinstance(result, Exception):
                raise result
            return result
        return call

    def test_characters_are_kept_for_a_while(self):
        self.client.client.get_genshin_detailed_characters = self._answer(copy.deepcopy(GENSHIN))  # raw data
        for _ in range(2):
            builds = asyncio.run(self.client.fetch("genshin", "618285856"))
        self.assertEqual([b.name for b in builds], ["Furina"])
        self.assertEqual(self.calls, 1)
        self.assertEqual(self.client.cached("genshin", "618285856"), builds)

    def test_records_read_only_the_zzz_agents_they_show(self):
        asked = []

        async def info(ids, uid):
            asked.append(list(ids))
            return [genshin.models.ZZZFullAgent(**ZZZ) for _ in ids]

        self.client.client.get_zzz_agent_info = info
        ellen = str(ZZZ["id"])
        builds = asyncio.run(self.client.zzz_agents("1300003409", [ellen, "1021", "1031", "1041", "1061", "1071"]))
        self.assertEqual(asked, [[int(ellen), 1021, 1031, 1041, 1061], [1071]])  # five at a time, nothing else
        self.assertEqual(builds[0].name, "Ellen")
        # With every agent already read for a lookup, nothing is asked again
        self.client._cache[("zzz", "1300003409")] = (float("inf"), builds[:1])
        asked.clear()
        self.assertEqual([b.name for b in asyncio.run(self.client.zzz_agents("1300003409", [ellen]))], ["Ellen"])
        self.assertEqual(asked, [])

    def test_private_profiles_are_remembered(self):
        private = genshin.DataNotPublic({"retcode": 10102, "message": "Data is not public for the user"})
        self.client.client.get_genshin_detailed_characters = self._answer(private)
        for _ in range(2):
            with self.assertRaisesRegex(HoyolabError, "private"):
                asyncio.run(self.client.fetch("genshin", "618285856"))
        self.assertEqual(self.calls, 1)  # asking again would only use up the 30 UIDs a day

    def test_other_players_builds_are_refused_and_remembered(self):
        refused = genshin.errors.UserNotesAccessDenied({"retcode": 10104, "message": "Cannot view real-time notes of other users."})
        self.client.client.get_genshin_detailed_characters = self._answer(refused)
        for _ in range(2):
            with self.assertRaisesRegex(HoyolabError, "only shares these builds with the player"):
                asyncio.run(self.client.fetch("genshin", "618285856"))
        self.assertEqual(self.calls, 1)

    def test_daily_limit_is_explained(self):
        limit = genshin.TooManyRequests({"retcode": 10101, "message": "Cannot get data for more than 30 accounts"})
        self.client.client.get_starrail_characters = self._answer(limit)
        with self.assertRaisesRegex(HoyolabError, "30 players"):
            asyncio.run(self.client.fetch("hsr", "800069903"))


class LinkTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "data" / "hoyolab_links.json"
        self.key_file = Path(self.dir.name) / ".hoyolab.key"
        self.key = load_key(self.key_file)
        self.links = LinkStore(self.path, self.key)

    def tearDown(self):
        self.dir.cleanup()

    def test_game_accounts_become_uids_per_game(self):
        accounts = [SimpleNamespace(game_biz="hk4e_global", uid=700000001), SimpleNamespace(game_biz="hkrpg_global", uid=714485603),
                    SimpleNamespace(game_biz="bh3_global", uid=1), SimpleNamespace(game_biz="nap_global", uid=1500000001)]
        self.assertEqual(games_of(accounts), {"genshin": ["700000001"], "hsr": ["714485603"], "zzz": ["1500000001"]})
        self.assertEqual(cookie_string(" 1 ", "v2_x", "m"), "ltuid_v2=1; ltoken_v2=v2_x; ltmid_v2=m")

    def test_links_are_private_and_survive_a_restart(self):
        self.links.link(42, "ltuid_v2=1; ltoken_v2=v2_x; ltmid_v2=m", {"hsr": ["714485603"]})
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)  # only the bot's own user can read it
        again = LinkStore(self.path, load_key(self.key_file))  # the same key is read back
        self.assertEqual(again.cookies_for("hsr", "714485603"), "ltuid_v2=1; ltoken_v2=v2_x; ltmid_v2=m")
        self.assertIsNone(again.cookies_for("genshin", "714485603"))
        self.assertEqual(again.unlink(42), {"hsr": ["714485603"]})
        self.assertIsNone(LinkStore(self.path, self.key).cookies_for("hsr", "714485603"))
        self.assertIsNone(again.unlink(42))

    def test_cookies_are_encrypted_with_a_key_outside_the_data_folder(self):
        self.links.link(42, "ltuid_v2=1; ltoken_v2=v2_secret; ltmid_v2=m", {"hsr": ["714485603"]})
        self.assertNotIn("v2_secret", self.path.read_text())
        self.assertEqual(stat.S_IMODE(os.stat(self.key_file).st_mode), 0o600)
        self.assertNotEqual(self.key_file.parent, self.path.parent)
        # With another key (say the data folder was copied to a new server) the links can't be read.
        other = LinkStore(self.path, load_key(Path(self.dir.name) / "other.key"))
        self.assertIsNone(other.cookies_for("hsr", "714485603"))
        self.assertEqual(load_key(self.key_file, env_key="abc="), b"abc=")

    def test_links_saved_before_encryption_get_encrypted(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"42": {"cookies": "ltoken_v2=v2_old", "uids": {"hsr": ["714485603"]}}}))
        links = LinkStore(self.path, self.key)
        self.assertEqual(links.cookies_for("hsr", "714485603"), "ltoken_v2=v2_old")
        self.assertNotIn("v2_old", self.path.read_text())

    def test_a_linked_uid_uses_its_owners_login(self):
        client = HoyolabClient(None, Assets("data"), self.links)
        self.assertFalse(client.available("hsr", "714485603"))  # no server login and nobody linked it
        self.links.link(42, "ltuid_v2=1; ltoken_v2=v2_x; ltmid_v2=m", {"hsr": ["714485603"]})
        self.assertTrue(client.available("hsr", "714485603"))
        linked, own = client._client_for("hsr", "714485603")
        self.assertTrue(own)
        self.assertEqual(dict(linked.cookie_manager.cookies)["ltuid_v2"], "1")
        self.assertFalse(client.available("hsr", "800069903"))
        self.assertFalse(client.linked("hsr", "800069903"))
        self.links.link(43, "ltuid_v2=2; ltoken_v2=v2_y; ltmid_v2=n", {"hsr": ["800069903"]})
        self.assertTrue(client.linked("hsr", "800069903"))  # its owner's own login: read HoYoLAB first
        self.links.unlink(43)
        self.links.unlink(42)
        client.forget({"hsr": ["714485603"]})
        self.assertFalse(client.available("hsr", "714485603"))


if __name__ == "__main__":
    unittest.main()


class ZzzOutfitTest(unittest.TestCase):
    def test_outfit_picture_comes_from_enka_when_known(self):
        assets = Assets("data")
        assets.load()
        plain = zzz_build(assets, genshin.models.ZZZFullAgent(**ZZZ))
        # HoYoLAB names the outfit at the end of the picture's file name
        banner = "https://example.invalid/role_vertical_painting_1191_{}.png"
        known = zzz_build(assets, genshin.models.ZZZFullAgent(**{**ZZZ, "role_vertical_painting_url": banner.format(3111911)}))
        unknown = zzz_build(assets, genshin.models.ZZZFullAgent(**{**ZZZ, "role_vertical_painting_url": banner.format(3119999)}))
        self.assertTrue(known.art_url.startswith("https://enka.network/ui/zzz/"))
        self.assertNotEqual(known.art_url, plain.art_url)
        self.assertEqual(unknown.art_url, banner.format(3119999))
