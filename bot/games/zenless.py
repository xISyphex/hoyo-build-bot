"""Zenless Zone Zero: https://enka.network/api/zzz/uid/{uid}

Like Star Rail, final stats are not in the response. They are computed with the
formulas from Enka's ZZZ docs (docs/zzz/api.md, "Formulas"): agent base stats
from avatars.json, the "approximate" W-Engine and drive disc scaling, and
substats as base value x roll count.

Property IDs end in 1 (base), 2 (percent) or 3 (flat), so one rule covers all:
final = base * (1 + percent / 10000) + flat.
"""

from __future__ import annotations

import math
from collections import defaultdict

from ..assets import Assets
from ..models import CharacterBuild, Gear, PlayerProfile, Stat, Weapon
from . import fmt_int, parse_each

RARITY = {4: "S", 3: "A", 2: "B"}
ELEMENTS = {
    "Elec": "Electric",
    "Physics": "Physical",
    "Fire": "Fire",
    "Ice": "Ice",
    "Ether": "Ether",
    "FireFrost": "Frost",
    "AuricEther": "Auric Ink",
    "Wind": "Wind",
}

# stat group (property id // 100) -> (display name, kind)
GROUPS = {
    111: ("HP", "int"),
    121: ("ATK", "int"),
    131: ("DEF", "int"),
    122: ("Impact", "int"),
    201: ("CRIT Rate", "pct"),
    211: ("CRIT DMG", "pct"),
    312: ("Anomaly Proficiency", "int"),
    314: ("Anomaly Mastery", "int"),
    231: ("PEN Ratio", "pct"),
    232: ("PEN", "int"),
    305: ("Energy Regen", "regen"),
    315: ("Physical DMG Bonus", "pct"),
    316: ("Fire DMG Bonus", "pct"),
    317: ("Ice DMG Bonus", "pct"),
    318: ("Electric DMG Bonus", "pct"),
    319: ("Ether DMG Bonus", "pct"),
    323: ("Wind DMG Bonus", "pct"),
    # Rupture agents: Sheer Force (worked out, see _corrections) and Adrenaline instead of Energy
    123: ("Sheer Force", "int"),
    320: ("Automatic Adrenaline Accumulation", "regen"),
    # Armorer agents: Laceration DMG and Sharpness instead of Energy
    213: ("Laceration DMG", "pct"),
    324: ("Automatic Sharpness Accumulation", "regen"),
}
# Armorer agents' Sharp DMG Bonus: no property of its own (Enka's property list and Hakushin's agent stats have none),
# so it is 0% on the agent screen and only combat buffs raise it (their signature W-Engines' "Fire Sharp DMG increases
# by 10%"). The panel shows it in place of Anomaly Proficiency and Mastery, which Armorers don't use (Syphex).
SHARP_DMG = "Sharp DMG Bonus"
# RES Penetration ("ignores X% of the target's Fire DMG RES"): no property of its own either (Enka's property list and
# HoYoLAB's agent properties have none), so it is 0% on the agent screen and only combat buffs raise it. The panel
# shows the all-attribute one and the agent's own element's after PEN (Syphex).
ALL_RES_PEN = "All-Attribute RES PEN"


def res_pen_rows(element: str | None) -> list[Stat]:
    """The two RES PEN rows: all-attribute and the agent's element ("Fire RES PEN"), both 0% before combat."""
    return [Stat(ALL_RES_PEN, "0.0%")] + ([Stat(f"{element} RES PEN", "0.0%")] if element else [])


# the DMG Bonus stat group of each element type (Frost is Ice, Auric Ink is Ether, Genesis Flare is Fire)
ELEMENT_DMG = {"Physics": 315, "Fire": 316, "Ice": 317, "Elec": 318, "Ether": 319, "Wind": 323, "FireFrost": 317,
               "AuricEther": 319, "GenesisFlare": 316}
# Energy Regen is left out: Rupture agents have none, so it only shows when non-zero.
ALWAYS_SHOWN = [111, 121, 131, 122, 201, 211, 312, 314, 231, 232]
SHORT = {
    "HP": "HP", "ATK": "ATK", "DEF": "DEF", "Impact": "Impact", "CRIT Rate": "CRIT Rate",
    "CRIT DMG": "CRIT DMG", "Anomaly Proficiency": "AP", "Anomaly Mastery": "AM",
    "PEN Ratio": "PEN Ratio", "PEN": "PEN", "Energy Regen": "ER",
}
DISC_SCALE = {4: 0.2, 3: 0.25, 2: 0.3}
SKILLS = [(0, "Basic"), (2, "Dodge"), (6, "Assist"), (1, "Special"), (3, "Chain"), (5, "Core")]


def _prop_stat(prop_id: int, value: float) -> Stat:
    """A single gear/weapon line, e.g. 'ATK% 9.0%' or 'PEN 18'."""
    group, kind = prop_id // 100, prop_id % 100
    name, display = GROUPS.get(group, (str(prop_id), "int"))
    name = SHORT.get(name, name.replace(" Bonus", ""))
    if kind == 2:
        return Stat(f"{name}%", f"{value / 100:.1f}%")
    if display == "pct":
        return Stat(name, f"{value / 100:.1f}%")
    return Stat(name, fmt_int(value))


def _skill_levels(raw) -> dict[int, int]:
    if isinstance(raw, dict):
        return {int(k): int(v) for k, v in raw.items()}
    return {int(s.get("Index", 0)): int(s.get("Level", 1)) for s in raw or []}


def _element(types: list[str]) -> str:
    """First element we have a name for; e.g. Ye Shunguang is ["ZhenZhenAssault", "Physics"]."""
    for t in types:
        if t in ELEMENTS:
            return ELEMENTS[t]
    return types[0] if types else ""


# element types in the game data -> the name of the element icon on Nanoka (Hakushin's new home)
ELEMENT_ICONS = {"Elec": "Electric", "Physics": "Physical", "Fire": "Fire", "Ice": "Ice", "Ether": "Ether",
                 "FireFrost": "Frost", "AuricEther": "AuricInk", "GenesisFlare": "GenesisFlare", "Wind": "Wind"}


def specialty_icon(spec: str | None) -> str | None:
    """The specialty's symbol on Enka (IconAttack.png ... IconArmorer.png). Every specialty gets one, so a new one
    shows up too: when Enka lacks it, the card falls back to the same name on Hakushin (bot/card.py mirror_url)."""
    return f"https://enka.network/ui/zzz/Icon{spec}.png" if spec else None


# Ben's core passive: ATK + this share of his DEF, by core skill level (0 = none, 6 = F)
BEN_ATK_FROM_DEF = [0.4, 0.46, 0.52, 0.6, 0.66, 0.72, 0.8]
ARMORER_CRIT_FROM_CRIT_DMG = 0.35  # Armorer core passive: +0.35% initial CRIT Rate per 1% initial CRIT DMG
# Rupture agents' Sheer Force: 30% of ATK, and (every Rupture core passive) 0.1 per point of Max HP
SHEER_FROM_ATK, SHEER_FROM_HP = 0.3, 0.1


def _corrections(avatar_id: str, meta: dict, core: int, total) -> dict[int, float]:
    """Panel stats that come from other panel stats, which the game (and Enka's site, ZZZCard's corrections) add
    after everything else. Returns flat additions per stat group."""
    extra: dict[int, float] = {}
    if avatar_id == "1121" and 0 <= core < len(BEN_ATK_FROM_DEF):
        extra[121] = math.floor(math.floor(total(131)) * BEN_ATK_FROM_DEF[core])
    if meta.get("ProfessionType") == "Armorer":  # Sunbringer, Claret
        extra[201] = math.floor(total(211) * ARMORER_CRIT_FROM_CRIT_DMG)
    if meta.get("ProfessionType") == "Rupture":
        extra[123] = math.floor(total(121) * SHEER_FROM_ATK + total(111) * SHEER_FROM_HP)
    return extra


def dmg_element(meta: dict) -> str | None:
    """The element whose DMG Bonus the agent uses: "Fire" for Sunbringer (Genesis Flare), "Ice" for Miyabi (Frost)."""
    for t in meta.get("ElementTypes", []):
        if t in ELEMENT_DMG:
            return GROUPS[ELEMENT_DMG[t]][0].split(" ")[0]
    return None


def buff_context(assets: Assets, info: dict) -> dict:
    """What bot/zzz_buffs.py needs to count an agent's combat buffs: the agent, its core level and Mindscape, its
    W-Engine and refinement, its disc sets, specialty and element, and the stats worth highlighting."""
    avatar_id = str(info.get("Id"))
    meta = assets.data["zzz_avatars"].get(avatar_id, {})
    items = assets.data["zzz_equipments"].get("Items", {})
    sets: dict[str, int] = defaultdict(int)
    for entry in info.get("EquippedList") or []:
        suit = items.get(str((entry.get("Equipment") or {}).get("Id")), {}).get("SuitId")
        if suit:
            sets[str(suit)] += 1
    weapon = info.get("Weapon") or {}
    element = dmg_element(meta)
    specialty = meta.get("ProfessionType")
    highlight = [GROUPS[int(p) // 100][0] for p in meta.get("HighlightProps", []) if int(p) // 100 in GROUPS]
    highlight += [f"{element} DMG Bonus"] if element else []
    highlight += {"Rupture": ["Sheer Force", "Sheer DMG"], "Armorer": ["Laceration DMG", SHARP_DMG]}.get(specialty, [])
    return {"agent": avatar_id, "name": assets.zzz_text(meta.get("Name")), "core": int(info.get("CoreSkillEnhancement", 0)),
            "mindscape": int(info.get("TalentLevel", 0)), "weapon": str(weapon.get("Id")) if weapon else None,
            "refinement": int(weapon.get("UpgradeLevel", 1)) if weapon else 0, "sets": dict(sets),
            "specialty": specialty, "element": element, "highlight": highlight}


def parse_character(assets: Assets, info: dict) -> CharacterBuild:
    avatar_id = str(info["Id"])
    meta = assets.data["zzz_avatars"].get(avatar_id, {})
    level = int(info.get("Level", 1))
    promotion = int(info.get("PromotionLevel", 1))
    core = int(info.get("CoreSkillEnhancement", 0))
    mindscape = int(info.get("TalentLevel", 0))
    name = assets.zzz_text(meta.get("Name")) or f"Agent {avatar_id}"

    base: dict[int, float] = defaultdict(float)
    pct: dict[int, float] = defaultdict(float)
    flat: dict[int, float] = defaultdict(float)

    def add(prop_id: int, value: float) -> None:
        group, kind = divmod(int(prop_id), 100)
        {1: base, 2: pct, 3: flat}.get(kind, flat)[group] += value

    # Agent base stats (floored, as the docs recommend)
    promotions = meta.get("PromotionProps", [])
    cores = meta.get("CoreEnhancementProps", [])
    for prop, value in meta.get("BaseProps", {}).items():
        total = value + meta.get("GrowthProps", {}).get(prop, 0) * (level - 1) / 10000
        if 0 < promotion <= len(promotions):
            total += promotions[promotion - 1].get(prop, 0)
        if 0 <= core < len(cores):
            total += cores[core].get(prop, 0)
        add(int(prop), math.floor(total))

    # W-Engine
    weapon = None
    w = info.get("Weapon")
    if w:
        wmeta = assets.data["zzz_weapons"].get(str(w.get("Id")), {})
        wlevel = int(w.get("Level", 1))
        brk = int(w.get("BreakLevel", 0))
        stats = []
        main = wmeta.get("MainStat")
        if main:
            val = math.floor(main["PropertyValue"] * (1 + 0.1568166666666667 * wlevel + 0.8922 * brk))
            add(main["PropertyId"], val)
            stats.append(_prop_stat(main["PropertyId"], val))
        second = wmeta.get("SecondaryStat")
        if second:
            val = math.floor(second["PropertyValue"] * (1 + 0.3 * brk))
            add(second["PropertyId"], val)
            stats.append(_prop_stat(second["PropertyId"], val))
        weapon = Weapon(
            name=assets.zzz_text(wmeta.get("ItemName")) or f"W-Engine {w.get('Id')}",
            level=wlevel,
            refinement=int(w.get("UpgradeLevel", 1)),
            rarity=int(wmeta.get("Rarity", 0)),
            stats=stats,
            icon_url=f"https://enka.network{wmeta['ImagePath']}" if wmeta.get("ImagePath") else None,
        )

    # Drive discs
    equipments = assets.data["zzz_equipments"]
    gear: list[Gear] = []
    suit_counts: dict[str, int] = defaultdict(int)
    for slot_entry in info.get("EquippedList", []):
        disc = slot_entry.get("Equipment", {})
        item = equipments.get("Items", {}).get(str(disc.get("Id")), {})
        rarity = int(item.get("Rarity", 4))
        suit_id = str(item.get("SuitId", ""))
        suit = equipments.get("Suits", {}).get(suit_id, {})
        suit_counts[suit_id] += 1
        dlevel = int(disc.get("Level", 0))
        # Live responses use MainPropertyList; the docs call it MainStatList.
        mains = disc.get("MainPropertyList") or disc.get("MainStatList") or []
        main_stat = Stat("?", "?")
        if mains:
            m = mains[0]
            val = math.floor(m["PropertyValue"] * (1 + dlevel * DISC_SCALE.get(rarity, 0.2)))
            add(m["PropertyId"], val)
            main_stat = _prop_stat(m["PropertyId"], val)
        subs = []
        for sub in disc.get("RandomPropertyList") or []:
            rolls = int(sub.get("PropertyLevel", 1))
            val = sub["PropertyValue"] * rolls
            add(sub["PropertyId"], val)
            stat = _prop_stat(sub["PropertyId"], val)
            stat.rolls = rolls
            subs.append(stat)
        gear.append(
            Gear(
                slot=f"Disc {slot_entry.get('Slot', '?')}",
                set_name=assets.zzz_text(suit.get("Name")) or f"Set {suit_id}",
                level=dlevel,
                rarity=rarity,
                main=main_stat,
                subs=subs,
                # A disc's picture is its set's picture.
                piece_icon=f"https://enka.network{suit['Icon']}" if suit.get("Icon") else None,
            )
        )
    gear.sort(key=lambda g: g.slot)

    set_bonuses = []
    for suit_id, count in sorted(suit_counts.items(), key=lambda kv: -kv[1]):
        suit = equipments.get("Suits", {}).get(suit_id, {})
        if count >= 2:
            for prop, value in suit.get("SetBonusProps", {}).items():
                add(int(prop), value)
        suit_name = assets.zzz_text(suit.get("Name")) or f"Set {suit_id}"
        if count >= 4:
            set_bonuses.append(f"4pc {suit_name}")
        elif count >= 2:
            set_bonuses.append(f"2pc {suit_name}")

    def total_of(group: int) -> float:
        return base[group] * (1 + pct[group] / 10000) + flat[group]

    for group, value in _corrections(avatar_id, meta, core, total_of).items():
        flat[group] += value

    stats = []
    for group, (label, display) in GROUPS.items():
        total = total_of(group)
        if group not in ALWAYS_SHOWN and not total:
            continue
        if display == "pct":
            stats.append(Stat(label, f"{total / 100:.1f}%"))
        elif display == "regen":
            stats.append(Stat(label, f"{total / 100:.2f}"))
        else:
            stats.append(Stat(label, fmt_int(math.floor(total))))
        if group == 213 and meta.get("ProfessionType") == "Armorer":
            stats.append(Stat(SHARP_DMG, "0.0%"))
        if group == 232:
            stats += res_pen_rows(dmg_element(meta))

    levels = _skill_levels(info.get("SkillLevelList"))
    bonus = 4 if mindscape >= 5 else 2 if mindscape >= 3 else 0
    talents = []
    for index, label in SKILLS:
        if index == 5:
            talents.append(Stat(label, "ABCDEF"[core - 1] if core else "-"))
        elif index in levels:
            talents.append(Stat(label, f"{levels[index] + bonus}" + (" ★" if bonus else "")))

    elements = meta.get("ElementTypes", [])
    skin = (meta.get("Skins") or {}).get(str(info.get("SkinId", "")))  # wearing an outfit: its pictures instead
    image = (skin or {}).get("Image") or meta.get("Image")
    icon = (skin or {}).get("CircleIcon") or meta.get("CircleIcon") or image
    return CharacterBuild(
        game="zzz",
        character_id=avatar_id,
        name=name,
        level=level,
        rarity=int(meta.get("Rarity", 0)),
        element=_element(elements),
        constellation=mindscape,
        icon_url=f"https://enka.network{icon}" if icon else None,
        stats=stats,
        talents=talents,
        weapon=weapon,
        gear=gear,
        set_bonuses=set_bonuses,
        notes=["W-Engine and disc main stats use Enka's approximate formulas and may be off by 1."],
        art_url=f"https://enka.network{image}" if image else None,
        path_icon=specialty_icon(meta.get("ProfessionType")),
        element_icon=next((f"https://static.nanoka.cc/assets/zzz/Icon{ELEMENT_ICONS[t]}.webp" for t in elements if t in ELEMENT_ICONS), None),
        calc=buff_context(assets, info),
    )


def maxed(info: dict) -> dict:
    """The showcase entry as if the agent were fully built: Lv. 60, core skill F, skills at 12 (mindscapes stay as
    they are). For what-if builds (bot/borrow.py)."""
    levels = {**_skill_levels(info.get("SkillLevelList")), **{index: 12 for index in (0, 1, 2, 3, 6)}}
    return {**info, "Level": 60, "PromotionLevel": 6, "CoreSkillEnhancement": 6,
            "SkillLevelList": [{"Index": i, "Level": lvl} for i, lvl in sorted(levels.items())]}


def parse_profile(assets: Assets, uid: str, data: dict) -> PlayerProfile:
    player = data.get("PlayerInfo", {})
    profile = player.get("SocialDetail", {}).get("ProfileDetail", {})
    avatars = (player.get("ShowcaseDetail") or {}).get("AvatarList") or []
    characters = parse_each(parse_character, assets, avatars, "zzz")
    return PlayerProfile(
        game="zzz",
        uid=uid,
        nickname=profile.get("Nickname", "Unknown"),
        level=int(profile.get("Level", 0)),
        characters=characters,
        ttl=int(data.get("ttl", 60)),
        profile_url=f"https://enka.network/zzz/{uid}/",
        showcase_names=[c.name for c in characters],
    )


def rarity_letter(rarity: int) -> str:
    return RARITY.get(rarity, "?")
