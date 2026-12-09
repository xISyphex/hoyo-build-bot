"""HoYoLAB's Battle Chronicle: every character a player owns, not just the in-game showcase.

Only used for characters Enka.Network can't show, because one HoYoLAB account may look up at most 30 different
UIDs a day. It needs the cookies of a HoYoLAB account (HOYOLAB_COOKIES, kept on the bot's server like the token),
and only works for players whose Battle Chronicle is public.

Names, art and icons come from the same game data as the Enka cards (looked up by character ID), so both kinds of
card look the same; levels, stats and gear come from HoYoLAB.
"""

from __future__ import annotations

import asyncio
import dataclasses
import logging
import math
import re
import time

import genshin
import pydantic

from .assets import Assets
from .effective import EffectiveStats
from .games import genshin as gi
from .games import starrail as sr
from .games import zenless as zz
from .games import fmt_int
from .hoyolab_links import LinkStore
from .models import CharacterBuild, Gear, Stat, Weapon
from .records import Record, read_records

log = logging.getLogger(__name__)
CALENDAR_SECONDS = 45 * 60  # the server login's calendars are read again every 30 minutes (warm_calendars)

CACHE_SECONDS = 30 * 60
NOTE = "From HoYoLAB: this character isn't on the player's in-game showcase."


class HoyolabError(Exception):
    """Raised with a message that is safe to show to Discord users."""


def _num(text) -> float:
    """'1,234' -> 1234.0, '46.6%' -> 46.6, '' -> 0."""
    match = re.search(r"-?\d+(?:\.\d+)?", str(text or "").replace(",", ""))
    return float(match.group()) if match else 0.0


def _is_pct(text) -> bool:
    return "%" in str(text or "")


def _sets(gear: list[Gear]) -> list[str]:
    counts: dict[str, int] = {}
    for piece in gear:
        counts[piece.set_name] = counts.get(piece.set_name, 0) + 1
    bonuses = []
    for name, count in sorted(counts.items(), key=lambda kv: -kv[1]):
        if count >= 4:
            bonuses.append(f"4pc {name}")
        elif count >= 2:
            bonuses.append(f"2pc {name}")
    return bonuses


# --- Genshin -----------------------------------------------------------------------------------------------------

# HoYoLAB's property types are the game's own fight property numbers.
GI_PROPS = {
    1: "FIGHT_PROP_BASE_HP", 2: "FIGHT_PROP_HP", 3: "FIGHT_PROP_HP_PERCENT", 4: "FIGHT_PROP_BASE_ATTACK",
    5: "FIGHT_PROP_ATTACK", 6: "FIGHT_PROP_ATTACK_PERCENT", 7: "FIGHT_PROP_BASE_DEFENSE", 8: "FIGHT_PROP_DEFENSE",
    9: "FIGHT_PROP_DEFENSE_PERCENT", 20: "FIGHT_PROP_CRITICAL", 22: "FIGHT_PROP_CRITICAL_HURT",
    23: "FIGHT_PROP_CHARGE_EFFICIENCY", 26: "FIGHT_PROP_HEAL_ADD", 28: "FIGHT_PROP_ELEMENT_MASTERY",
    30: "FIGHT_PROP_PHYSICAL_ADD_HURT", 40: "FIGHT_PROP_FIRE_ADD_HURT", 41: "FIGHT_PROP_ELEC_ADD_HURT",
    42: "FIGHT_PROP_WATER_ADD_HURT", 43: "FIGHT_PROP_GRASS_ADD_HURT", 44: "FIGHT_PROP_WIND_ADD_HURT",
    45: "FIGHT_PROP_ROCK_ADD_HURT", 46: "FIGHT_PROP_ICE_ADD_HURT",
}
GI_SLOTS = dict(enumerate(gi.SLOT_ORDER, start=1))  # pos 1 = Flower ... 5 = Circlet
GI_ELEMENT_DMG = {"Pyro": 40, "Electro": 41, "Hydro": 42, "Dendro": 43, "Anemo": 44, "Geo": 45, "Cryo": 46}


def _gi_stat(prop_type: int, value) -> Stat:
    return gi._prop(GI_PROPS.get(prop_type, str(prop_type)), _num(value))


def genshin_build(assets: Assets, char) -> CharacterBuild:
    """One genshin.py GenshinDetailCharacter as a build card."""
    skeleton = gi.parse_character(assets, {"avatarId": char.id, "propMap": {"4001": {"val": char.level}}})
    final = {}
    for prop in [*char.base_properties, *char.selected_properties, *char.extra_properties, *char.element_properties]:
        final.setdefault(prop.info.type, prop.final)

    def pct(t):
        return f"{_num(final.get(t)):.1f}%"

    stats = [
        Stat("HP", fmt_int(_num(final.get(2000)))),
        Stat("ATK", fmt_int(_num(final.get(2001)))),
        Stat("DEF", fmt_int(_num(final.get(2002)))),
        Stat("Elemental Mastery", fmt_int(_num(final.get(28)))),
        Stat("CRIT Rate", pct(20)),
        Stat("CRIT DMG", pct(22)),
        Stat("Energy Recharge", pct(23)),
    ]
    element = skeleton.element if skeleton.element in GI_ELEMENT_DMG else str(char.element).title()
    if _num(final.get(GI_ELEMENT_DMG.get(element))):
        stats.append(Stat(f"{element} DMG Bonus", pct(GI_ELEMENT_DMG[element])))
    if element != "Physical" and _num(final.get(30)):
        stats.append(Stat("Physical DMG Bonus", pct(30)))
    if _num(final.get(26)):
        stats.append(Stat("Healing Bonus", pct(26)))

    active = [s for s in char.skills if s.skill_type == 1][:3]
    talents = [Stat(label, str(s.level)) for label, s in zip(gi.TALENT_LABELS, active)]

    w = char.weapon
    weapon = Weapon(
        name=w.name, level=w.level, refinement=w.refinement, rarity=w.rarity,
        stats=[_gi_stat(p.info.type, p.final) for p in (w.main_stat, w.sub_stat) if p],
        icon_url=w.icon or None,
    )
    gear = []
    for art in char.artifacts:
        subs = [_gi_stat(s.info.type, s.value) for s in art.sub_stats]
        for stat, sub in zip(subs, art.sub_stats):
            stat.rolls = sub.times + 1  # times counts the upgrades, without the first roll
        gear.append(Gear(
            slot=GI_SLOTS.get(art.pos, "?"), set_name=art.set.name, level=art.level, rarity=art.rarity,
            main=_gi_stat(art.main_stat.info.type, art.main_stat.value), subs=subs, piece_icon=art.icon or None,
        ))
    gear.sort(key=lambda g: gi.SLOT_ORDER.index(g.slot) if g.slot in gi.SLOT_ORDER else 99)

    return dataclasses.replace(
        skeleton,
        name=skeleton.name if not skeleton.name.startswith("Character ") else char.name,
        level=char.level,
        element=element,
        constellation=char.constellation,
        stats=stats,
        talents=talents,
        weapon=weapon,
        gear=gear,
        set_bonuses=_sets(gear),
        notes=[NOTE], source="hoyolab",
        icon_url=skeleton.icon_url or char.icon,
    )


# --- Star Rail ---------------------------------------------------------------------------------------------------

SR_NAMES = {
    "Energy Regeneration Rate": "Energy Regen Rate",
    "Outgoing Healing Boost": "Outgoing Healing",
    "Break Effect": "Break Effect",
}
SR_ALWAYS = {"HP", "ATK", "DEF", "SPD", "CRIT Rate", "CRIT DMG", "Break Effect", "Energy Regen Rate",
             "Effect Hit Rate", "Effect RES"}
SR_SLOTS = dict(enumerate(sr.SLOT_ORDER, start=1))  # pos 1 = Head ... 6 = Link Rope
SR_TALENTS = dict(zip(("Point01", "Point02", "Point03", "Point04"), sr.TALENT_LABELS))


def _sr_stat(name: str, value, gear: bool = False) -> Stat:
    name = SR_NAMES.get(name, name)
    if gear:
        name = name.replace(" Boost", "")
        if _is_pct(value) and name in ("HP", "ATK", "DEF", "SPD"):
            name += "%"
    if _is_pct(value):
        return Stat(name, f"{_num(value):.1f}%")
    return Stat(name, f"{_num(value):.1f}" if name == "SPD" and _num(value) % 1 else fmt_int(_num(value)))


def _sr_promotion(level: int) -> int:
    """The ascension a level needs at least (HoYoLAB doesn't send it)."""
    return max(0, min(6, -(-(level - 20) // 10)))


def _sr_bare(char) -> dict:
    """The character as a showcase entry without relics: level, eidolons, light cone and traces, for bot/optimize.py."""
    info = {"avatarId": char.id, "level": char.level, "promotion": _sr_promotion(char.level), "rank": char.rank,
            "skillTreeList": [{"pointId": int(s.point_id), "level": max(int(s.level), 1)}
                              for s in getattr(char, "skills", None) or [] if s.is_activated and str(s.point_id).isdigit()]}
    if char.equip:
        e = char.equip
        info["equipment"] = {"tid": e.id, "level": e.level, "rank": e.rank, "promotion": _sr_promotion(e.level)}
    return info


def starrail_build(assets: Assets, char) -> CharacterBuild:
    """One genshin.py Star Rail character (detailed, or simple when HoYoLAB hides the details) as a build card."""
    skeleton = sr.parse_character(assets, {"avatarId": char.id, "level": char.level, "rank": char.rank})
    notes = [NOTE]
    properties = getattr(char, "properties", None)
    stats = [_sr_stat(p.info.name, p.final) for p in properties or []]
    # Like the Enka cards: bonuses the character doesn't have (0%) are left out, the core stats always shown.
    stats = [st for st in stats if st.name in SR_ALWAYS or _num(st.value)]
    talents = []
    for skill in getattr(char, "skills", None) or []:
        if skill.anchor in SR_TALENTS and skill.point_type == 2:
            talents.append(Stat(SR_TALENTS[skill.anchor], str(skill.level)))
    talents.sort(key=lambda t: sr.TALENT_LABELS.index(t.name))

    weapon = None
    if char.equip:
        e = char.equip
        weapon = Weapon(name=e.name, level=e.level, refinement=e.rank, rarity=e.rarity,
                        icon_url=f"{sr.SRR_IMAGES}light_cone_preview/{e.id}.png")
    gear = []
    for relic in [*char.relics, *char.ornaments]:
        main = getattr(relic, "main_property", None)
        subs = []
        for p in getattr(relic, "properties", None) or []:
            stat = _sr_stat(p.info.property_name_relic or p.info.name, p.value, gear=True)
            stat.rolls = p.times
            subs.append(stat)
        slot = SR_SLOTS.get(relic.pos, "?")
        set_id = assets.data["hsr_relics"].get(str(relic.id), {}).get("SetID")
        set_name = (assets.hsr_set_name(set_id) if set_id else None) or relic.name
        gear.append(Gear(
            slot=slot, set_name=set_name, level=relic.level, rarity=relic.rarity,
            # Without details, HoYoLAB only says which piece it is and its level.
            main=_sr_stat(main.info.property_name_relic or main.info.name, main.value, gear=True) if main
            else Stat(slot, f"+{relic.level}"),
            subs=subs, piece_icon=relic.icon or None,
        ))
    gear.sort(key=lambda g: sr.SLOT_ORDER.index(g.slot) if g.slot in sr.SLOT_ORDER else 99)
    if not properties:
        notes.append("HoYoLAB doesn't share this player's stats or relic stats, only levels and gear.")
    outfit = getattr(char, "is_wearing_outfit", False)  # HoYoLAB's pictures then show the outfit
    return dataclasses.replace(
        skeleton, bare=_sr_bare(char), level=char.level, constellation=char.rank, stats=stats, talents=talents or skeleton.talents,
        weapon=weapon, gear=gear, set_bonuses=_sets(gear), notes=notes, source="hoyolab",
        art_url=char.image if outfit and getattr(char, "image", None) else skeleton.art_url,
        outfit_icon=char.icon if outfit and getattr(char, "icon", None) else None,
    )


# --- Zenless Zone Zero -------------------------------------------------------------------------------------------

ZZZ_RARITY = {"S": 4, "A": 3, "B": 2}
ZZZ_NAMES = {"Energy Regen": "Energy Regen", "Anomaly Proficiency": "Anomaly Proficiency"}
ZZZ_SKILLS = dict(zz.SKILLS)  # skill type -> label; 5 is the core skill


def _zzz_line(prop) -> Stat:
    """A disc or W-Engine line: the property IDs are the game's own, so Enka's naming applies."""
    pid = int(prop.type)
    value = _num(prop.value)
    _, kind = zz.GROUPS.get(pid // 100, ("", "int"))
    return zz._prop_stat(pid, value * 100 if _is_pct(prop.value) or kind == "pct" else value)


# One roll of each disc substat on an S-rank disc (A-rank rolls are 2/3 of it, B-rank 1/3). HoYoLAB only gives the
# total, so the rolls are worked out from it.
ZZZ_ROLL = {11103: 112, 11102: 3.0, 12103: 19, 12102: 3.0, 13103: 15, 13102: 4.8, 20103: 2.4, 21103: 4.8,
            31203: 9, 23203: 9}
ZZZ_ROLL_SCALE = {"S": 1, "A": 2 / 3, "B": 1 / 3}


def _zzz_sub(prop, rarity: str) -> Stat:
    stat = _zzz_line(prop)
    one = ZZZ_ROLL.get(int(prop.type), 0) * ZZZ_ROLL_SCALE.get(rarity, 1)
    if one:
        stat.rolls = max(1, round(_num(prop.value) / one))
    return stat


def _zzz_units(prop) -> float:
    """A HoYoLAB line's value the way the showcase counts it: percentages in hundredths ("7.2%" -> 720)."""
    _, kind = zz.GROUPS.get(int(prop.type) // 100, ("", "int"))
    return _num(prop.value) * 100 if _is_pct(prop.value) or kind == "pct" else _num(prop.value)


def _zzz_raw(assets: Assets, agent) -> dict:
    """The agent as a showcase entry, so bot/borrow.py can swap gear with HoYoLAB's agents too. HoYoLAB gives a
    disc line's total; the showcase stores what it is built from (the main stat at level 0, one roll of a substat)."""
    core = next((s.level for s in agent.skills if int(s.type) == 5), 1)
    info: dict = {"Id": agent.id, "Level": agent.level, "PromotionLevel": min(6, (max(agent.level, 1) + 9) // 10),
                  "TalentLevel": agent.rank, "CoreSkillEnhancement": max(0, min(6, core - 1)),
                  "SkillLevelList": [{"Index": int(s.type), "Level": s.level} for s in agent.skills if int(s.type) != 5]}
    if getattr(agent, "outfit_id", None):
        info["SkinId"] = agent.outfit_id
    w = agent.w_engine
    if w:
        # The ascension isn't sent: it is the one whose base ATK (or other main stat) matches the one shown.
        main = (assets.data["zzz_weapons"].get(str(w.id), {}).get("MainStat") or {}).get("PropertyValue", 0)
        shown = _num(w.main_properties[0].value) if w.main_properties else 0
        brk = min(range(6), key=lambda b: abs(math.floor(main * (1 + 0.1568166666666667 * w.level + 0.8922 * b)) - shown))
        info["Weapon"] = {"Id": w.id, "Level": w.level, "BreakLevel": brk if main and shown else min(5, w.level // 10),
                          "UpgradeLevel": int(w.refinement)}
    items = assets.data["zzz_equipments"].get("Items", {})
    info["EquippedList"] = []
    for disc in agent.discs:
        rarity = int(items.get(str(disc.id), {}).get("Rarity", ZZZ_RARITY.get(disc.rarity, 4)))
        grow = 1 + disc.level * zz.DISC_SCALE.get(rarity, 0.2)
        subs = []
        for prop in disc.properties:
            rolls = _zzz_sub(prop, disc.rarity).rolls or 1
            subs.append({"PropertyId": int(prop.type), "PropertyValue": _zzz_units(prop) / rolls, "PropertyLevel": rolls})
        info["EquippedList"].append({"Slot": disc.position, "Equipment": {
            "Id": disc.id, "Level": disc.level,
            # half a point on top, so that rounding down after growing it lands on the value shown
            "MainPropertyList": [{"PropertyId": int(p.type), "PropertyValue": (_zzz_units(p) + 0.5) / grow}
                                 for p in disc.main_properties[:1]],
            "RandomPropertyList": subs}})
    return info


def zzz_build(assets: Assets, agent) -> CharacterBuild:
    """One genshin.py ZZZFullAgent as a build card."""
    outfit = getattr(agent, "outfit_id", None)
    plain = zz.parse_character(assets, {"Id": agent.id, "Level": agent.level, "TalentLevel": agent.rank})
    # in an outfit, Enka's picture of it when Enka knows the outfit (full body, like every other card's)
    skeleton = zz.parse_character(assets, {"Id": agent.id, "Level": agent.level, "TalentLevel": agent.rank, "SkinId": outfit}) if outfit else plain
    stats = [Stat(ZZZ_NAMES.get(p.name, p.name), p.final) for p in agent.properties if p.final not in ("", None)]
    if stats and (skeleton.calc or {}).get("specialty") == "Armorer" and not any("Sharp DMG" in st.name for st in stats):
        # HoYoLAB may not list it (it is 0% on the agent screen): after Laceration DMG, as the showcase's cards have it
        at = next((i + 1 for i, st in enumerate(stats) if st.name.startswith("Laceration")), len(stats))
        stats.insert(at, Stat(zz.SHARP_DMG, "0.0%"))
    if stats and not any("RES PEN" in st.name for st in stats):
        # nor RES PEN (no property for it): after PEN, as the showcase's cards have it
        at = next((i + 1 for i, st in enumerate(stats) if st.name == "PEN"), len(stats))
        stats[at:at] = zz.res_pen_rows(zz.dmg_element(assets.data["zzz_avatars"].get(str(agent.id), {})))
    talents = []
    for label in [label for _, label in zz.SKILLS]:
        skill = next((s for s in agent.skills if ZZZ_SKILLS.get(int(s.type)) == label), None)
        if skill is None:
            continue
        if label == "Core":
            talents.append(Stat(label, "ABCDEF"[skill.level - 2] if 2 <= skill.level <= 7 else "-"))
        else:
            talents.append(Stat(label, str(skill.level)))

    weapon = None
    if agent.w_engine:
        w = agent.w_engine
        weapon = Weapon(name=w.name, level=w.level, refinement=int(w.refinement), rarity=ZZZ_RARITY.get(w.rarity, 0),
                        stats=[_zzz_line(p) for p in [*w.main_properties, *w.properties]], icon_url=w.icon or None)
    gear = []
    for disc in agent.discs:
        main = disc.main_properties[0] if disc.main_properties else None
        gear.append(Gear(
            slot=f"Disc {disc.position}", set_name=re.sub(r"\s*\[\d\]$", "", disc.name), level=disc.level,
            rarity=ZZZ_RARITY.get(disc.rarity, 0), main=_zzz_line(main) if main else Stat("?", "?"),
            subs=[_zzz_sub(p, disc.rarity) for p in disc.properties], piece_icon=disc.icon or None,
        ))
    gear.sort(key=lambda g: g.slot)
    try:
        raw = _zzz_raw(assets, agent)
    except Exception:  # gear swaps need it; the card doesn't
        log.exception("Could not rebuild a showcase entry for HoYoLAB agent %s", getattr(agent, "id", "?"))
        raw = {}
    return dataclasses.replace(
        skeleton, raw=raw, calc=zz.buff_context(assets, raw) if raw else skeleton.calc, level=agent.level,
        constellation=agent.rank, stats=stats or skeleton.stats,
        talents=talents or skeleton.talents, weapon=weapon, gear=gear, set_bonuses=_sets(gear), notes=[NOTE], source="hoyolab",
        # an outfit Enka doesn't know yet: HoYoLAB's own picture of it
        art_url=agent.banner_icon if outfit and skeleton.art_url == plain.art_url and getattr(agent, "banner_icon", None) else skeleton.art_url,
    )


# --- The client --------------------------------------------------------------------------------------------------

ERRORS = (
    (genshin.DataNotPublic, "Their HoYoLAB Battle Chronicle is private, so I can't see the rest of their characters."),
    (genshin.errors.UserNotesAccessDenied, "HoYoLAB only shares these builds with the player themselves, so I can't see the rest of their characters."),
    (genshin.AccountNotFound, "They don't have a HoYoLAB profile for this game, so I can't see the rest of their characters."),
    (genshin.TooManyRequests, "The bot has reached HoYoLAB's daily limit of 30 players. Characters off the showcase work again tomorrow."),
    (genshin.InvalidCookies, "The bot's HoYoLAB login has expired, so only showcase characters work for now."),
)

RECORD_ERRORS = (
    (genshin.DataNotPublic, "Their HoYoLAB Battle Chronicle is private, so their battle records can't be shown."
                            " They can make it public in HoYoLAB, or link their own account with `/hoyolab link`."),
    (genshin.AccountNotFound, "They don't have a HoYoLAB profile for this game, so there are no battle records to show."),
    (genshin.TooManyRequests, "The bot has reached HoYoLAB's daily limit of 30 players. Try again tomorrow."),
    (genshin.InvalidCookies, "The bot's HoYoLAB login has expired, so battle records can't be read right now."),
)


class HoyolabClient:
    """Reads HoYoLAB with the login of whoever linked the UID (/hoyolab link), else with the server's own
    (HOYOLAB_COOKIES), if there is one."""

    def __init__(self, cookies: str | None, assets: Assets, links: LinkStore | None = None,
                 effective: EffectiveStats | None = None):
        self.client = genshin.Client(cookies, lang="en-us") if cookies else None
        self.links = links
        self.effective = effective  # Genshin's substat recommendations are picked up from the details read here
        self._clients: dict[str, genshin.Client] = {}  # one per linked login
        self.assets = assets
        self.traits = None  # UnitTraits, for the element and path symbols on the patch card
        self._cache: dict[tuple[str, str], tuple[float, list[CharacterBuild]]] = {}
        self._locks: dict[tuple[str, str], asyncio.Lock] = {}
        # Answers like "private" are kept too: asking again would only use up the daily limit.
        self._failed: dict[tuple[str, str], tuple[float, str]] = {}
        self._calendars: dict[tuple[str, str], tuple[float, object]] = {}  # (game, linked UID or "") -> version info
        self._own_uids: dict[str, int] = {}  # the server's own account in each game, which calendars are read for

    def _client_for(self, game: str, uid: str) -> tuple[genshin.Client | None, bool]:
        """The client to ask about this UID, and whether it's the player's own linked login."""
        cookies = self.links.cookies_for(game, uid) if self.links else None
        if cookies:
            if cookies not in self._clients:
                self._clients[cookies] = genshin.Client(cookies, lang="en-us")
            return self._clients[cookies], True
        return self.client, False

    def linked(self, game: str, uid: str) -> bool:
        """Whether this UID's owner linked it (/hoyolab link), so HoYoLAB reads it with their own login."""
        return self._client_for(game, uid)[1]

    def available(self, game: str, uid: str) -> bool:
        """Whether HoYoLAB can be asked about this UID at all."""
        return self._client_for(game, uid)[0] is not None

    def forget(self, uids: dict[str, list[str]]) -> None:
        """Drops what's kept for these UIDs, e.g. after someone links or unlinks them."""
        for game, game_uids in uids.items():
            for uid in game_uids:
                self._cache.pop((game, uid), None)
                self._failed.pop((game, uid), None)
        still_linked = self.links.all_cookies() if self.links else set()
        self._clients = {c: client for c, client in self._clients.items() if c in still_linked}

    def cached(self, game: str, uid: str) -> list[CharacterBuild] | None:
        entry = self._cache.get((game, uid))
        return entry[1] if entry and entry[0] > time.monotonic() else None

    async def fetch(self, game: str, uid: str) -> list[CharacterBuild]:
        """Every character the player owns, as build cards. Cached for half an hour."""
        key = (game, uid)
        if (hit := self.cached(game, uid)) is not None:
            return hit
        async with self._locks.setdefault(key, asyncio.Lock()):
            if (hit := self.cached(game, uid)) is not None:
                return hit
            failed = self._failed.get(key)
            if failed and failed[0] > time.monotonic():
                raise HoyolabError(failed[1])
            client, linked = self._client_for(game, uid)
            if client is None:
                raise HoyolabError("HoYoLAB isn't set up for this player.")
            try:
                builds = await self._fetch(client, game, int(uid))
            except genshin.GenshinException as exc:
                message = next((m for kind, m in ERRORS if isinstance(exc, kind)), None)
                if linked and isinstance(exc, genshin.InvalidCookies):
                    message = "Their HoYoLAB link has expired. They can run `/hoyolab link` again."
                if message is None:
                    log.warning("HoYoLAB error for %s %s: %s", game, uid, exc)
                    raise HoyolabError("HoYoLAB returned an error, so only showcase characters work right now.") from exc
                if isinstance(exc, (genshin.DataNotPublic, genshin.AccountNotFound, genshin.errors.UserNotesAccessDenied)):
                    self._failed[key] = (time.monotonic() + CACHE_SECONDS, message)
                raise HoyolabError(message) from exc
            except Exception as exc:
                log.exception("Could not read HoYoLAB data for %s %s", game, uid)
                raise HoyolabError("Couldn't read HoYoLAB right now, so only showcase characters work.") from exc
            self._cache[key] = (time.monotonic() + CACHE_SECONDS, builds)
            now = time.monotonic()
            for k in [k for k, (expires, _) in self._cache.items() if expires < now]:
                self._cache.pop(k, None)
            for k in [k for k, (expires, _) in self._failed.items() if expires < now]:
                self._failed.pop(k, None)
            return builds

    async def zzz_agents(self, uid: str, ids: list[str]) -> list[CharacterBuild]:
        """Just these ZZZ agents' builds (one HoYoLAB request each, so far fewer than all of them): what the battle
        records need for W-Engine phases. The full list is used instead when it's already cached."""
        if (hit := self.cached("zzz", uid)) is not None:
            return [b for b in hit if b.character_id.split("-")[0] in ids]
        client, _ = self._client_for("zzz", uid)
        if client is None or not ids:
            return []
        builds = []
        try:
            chunks = await asyncio.gather(*(client.get_zzz_agent_info([int(i) for i in ids[start:start + 5]], uid=int(uid))
                                            for start in range(0, len(ids), 5)))  # a few per request, asked at once
            for item in (item for chunk in chunks for item in chunk):
                try:
                    builds.append(zzz_build(self.assets, item))
                except Exception:
                    log.exception("Could not read a HoYoLAB zzz agent (%s)", getattr(item, "id", "?"))
        except Exception as exc:
            log.info("No ZZZ agent details for %s: %s", uid, exc)
        return builds

    async def records(self, game: str, uid: str, modes: list[str]) -> list[Record]:
        """The player's battle records for these modes (see records.py)."""
        client, linked = self._client_for(game, uid)
        if client is None:
            raise HoyolabError("Battle records come from HoYoLAB, and the bot has no HoYoLAB login set up.")
        try:
            return await read_records(client, game, int(uid), modes)
        except genshin.GenshinException as exc:
            if linked and isinstance(exc, genshin.InvalidCookies):
                raise HoyolabError("Their HoYoLAB link has expired. They can run `/hoyolab link` again.") from exc
            message = next((m for kind, m in RECORD_ERRORS if isinstance(exc, kind)), None)
            if message is None:
                log.warning("HoYoLAB records error for %s %s: %s", game, uid, exc)
                message = "HoYoLAB returned an error. Try again later."
            raise HoyolabError(message) from exc

    async def profile(self, game: str, uid: str):
        """The player's HoYoLAB profile page (see stats.py)."""
        from .stats import read_profile

        client, linked = self._client_for(game, uid)
        if client is None:
            raise HoyolabError("Profiles come from HoYoLAB, and the bot has no HoYoLAB login set up.")
        try:
            return await read_profile(client, game, int(uid))
        except genshin.GenshinException as exc:
            if linked and isinstance(exc, genshin.InvalidCookies):
                raise HoyolabError("Their HoYoLAB link has expired. They can run `/hoyolab link` again.") from exc
            message = next((m.replace("battle records", "profile") for kind, m in RECORD_ERRORS if isinstance(exc, kind)), None)
            if message is None:
                log.warning("HoYoLAB profile error for %s %s: %s", game, uid, exc)
                message = "HoYoLAB returned an error. Try again later."
            raise HoyolabError(message) from exc

    async def _fetch(self, client: genshin.Client, game: str, uid: int) -> list[CharacterBuild]:
        builds = []
        if game == "genshin":
            data = await self._genshin_details(client, uid)
            raw = data.characters
            convert = genshin_build
        elif game == "hsr":
            try:
                data = await client.get_starrail_characters(uid)
            except (pydantic.ValidationError, KeyError, TypeError):  # relics come without stats when HoYoLAB hides them
                data = await client.get_starrail_characters(uid, simple=True)
            raw = data.avatar_list
            convert = starrail_build
        else:
            agents = await client.get_zzz_agents(uid)
            raw = []
            for start in range(0, len(agents), 5):  # a few at a time, one request per agent
                raw += await client.get_zzz_agent_info([a.id for a in agents[start:start + 5]], uid=uid)
            convert = zzz_build
        for item in raw:
            try:
                builds.append(convert(self.assets, item))
            except Exception:
                log.exception("Could not read a HoYoLAB %s character (%s)", game, getattr(item, "id", "?"))
        builds.sort(key=lambda b: (-b.rarity, -b.level, b.name))
        return builds

    async def _genshin_details(self, client: genshin.Client, uid: int) -> genshin.models.GenshinDetailCharacters:
        raw = await client.get_genshin_detailed_characters(uid, return_raw_data=True)
        if self.effective:
            self.effective.learn_genshin(raw)
        return genshin.models.GenshinDetailCharacters(**raw)

    async def patch(self, game: str, linked_uid: str | None = None):
        """The game's current version, its end and its banners, from HoYoLAB's calendars. Read with the caller's own
        login when they linked an account in this game (linked_uid, one of their own), else with the server's own
        login for its own account. The result's server is the one the times were read on. Kept for CALENDAR_SECONDS."""
        uid = linked_uid
        if uid and self.links and self.links.cookies_for(game, uid):
            client, _ = self._client_for(game, uid)
            try:
                return await self._patch(client, game, int(uid), (game, uid))
            except HoyolabError as exc:
                log.info("Reading the %s calendar with %s's own login failed (%s); using the server's", game, uid, exc)
        if self.client is None:
            raise HoyolabError("The bot has no HoYoLAB login, so it can't read the current version.")
        if game not in self._own_uids:
            try:
                accounts = await self.client.get_game_accounts()
            except Exception as exc:
                log.warning("Could not read the bot's own HoYoLAB accounts: %s", exc)
                raise HoyolabError("HoYoLAB didn't answer just now. Try again in a bit.") from exc
            biz = {"genshin": "hk4e", "hsr": "hkrpg", "zzz": "nap"}[game]
            own = [a for a in accounts if str(a.game_biz).startswith(biz)]
            if not own:
                raise HoyolabError("The bot's HoYoLAB account doesn't play this game, so it can't read its calendar.")
            self._own_uids[game] = int(own[0].uid)
        return await self._patch(self.client, game, self._own_uids[game], (game, ""))

    async def _patch(self, client: genshin.Client, game: str, uid: int, key: tuple[str, str]):
        from . import patch as patches
        from .card import server_name

        hit = self._calendars.get(key)
        if hit and hit[0] > time.monotonic():
            return hit[1]
        try:
            if game == "hsr":
                info = patches.hsr_patch(await client.get_starrail_event_calendar(uid), self.traits)
            elif game == "genshin":
                info = patches.genshin_patch(await client.get_genshin_event_calendar(uid), traits=self.traits)
            else:
                gacha, events = await asyncio.gather(client.get_zzz_gacha_calendar(uid), client.get_zzz_event_calendar(uid))

                def weapon_name(weapon_id) -> str | None:
                    meta = self.assets.data.get("zzz_weapons", {}).get(str(weapon_id), {})
                    return self.assets.zzz_text(meta.get("ItemName")) if meta else None

                def agent_name(agent_id) -> str | None:
                    meta = self.assets.data.get("zzz_avatars", {}).get(str(agent_id), {})
                    return self.assets.zzz_text(meta.get("Name")) if meta else None

                info = patches.zzz_patch(gacha, events, weapon_name, agent_name=agent_name)
        except Exception as exc:
            log.warning("Could not read the %s calendar: %s", game, exc)
            raise HoyolabError("HoYoLAB didn't answer just now. Try again in a bit.") from exc
        info.server = server_name(game, str(uid))
        self._calendars[key] = (time.monotonic() + CALENDAR_SECONDS, info)
        return info

    def cached_patch(self, game: str):
        """The calendar read with the server's own login, if one is in memory."""
        hit = self._calendars.get((game, ""))
        return hit[1] if hit else None

    async def warm_calendars(self, games) -> None:
        """Reads every game's calendar with the server's own login ahead of time (and again before it expires), so
        the patch commands answer straight from memory. Failures are only logged; the command reads it then."""
        for game in games:
            self._calendars.pop((game, ""), None)
            try:
                await self.patch(game)
            except Exception as exc:
                log.info("Couldn't read the %s calendar ahead of time: %s", game, exc)

    async def learn_own(self) -> None:
        """Reads the Genshin substat recommendations of every character on the server's own HoYoLAB account (they
        only come with a player's character details). Done once a day; failures are only logged."""
        if not (self.client and self.effective):
            return
        try:
            accounts = await self.client.get_game_accounts()
            for account in accounts:
                if str(account.game_biz).startswith("hk4e"):
                    await self._genshin_details(self.client, int(account.uid))
        except Exception as exc:
            log.warning("Could not read Genshin substat recommendations from HoYoLAB: %s", exc)
