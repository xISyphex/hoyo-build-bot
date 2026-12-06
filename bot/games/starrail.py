"""Honkai: Star Rail: https://enka.network/api/hsr/uid/{uid}

The API sends levels, IDs and relic roll counts but no final stats, so they are
computed here from Enka's honker_meta.json the same way the in-game character
panel does: (character base + light cone base) * (1 + %bonuses) + flat bonuses.
Conditional effects (light cone passives that need a trigger, 4pc sets with
conditions) are not in the meta file and are left out, as in-game.
"""

from __future__ import annotations

from collections import defaultdict

from ..assets import Assets
from ..models import CharacterBuild, Gear, PlayerProfile, Stat, Weapon
from . import fmt_int, fmt_pct, parse_each

ELEMENTS = {
    "Thunder": "Lightning",
    "Fire": "Fire",
    "Ice": "Ice",
    "Physical": "Physical",
    "Quantum": "Quantum",
    "Imaginary": "Imaginary",
    "Wind": "Wind",
}

SLOTS = {
    "HEAD": "Head",
    "HAND": "Hands",
    "BODY": "Body",
    "FOOT": "Feet",
    "NECK": "Planar Sphere",
    "OBJECT": "Link Rope",
}
SLOT_ORDER = list(SLOTS.values())
RELIC_ICONS = "https://enka.network/ui/hsr/SpriteOutput/ItemIcon/RelicIcons/"
# StarRailRes images: full character art and light cone cards.
SRR_IMAGES = "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/image/"
SRR_ICONS = "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/"
SRR_PATH_ICONS = "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/path/"
SRR_ELEMENT_ICONS = "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/element/"
# Path ids in the game data -> the name of the path icon in StarRailRes
PATH_ICONS = {"Warrior": "Destruction", "Rogue": "Hunt", "Mage": "Erudition", "Shaman": "Harmony", "Warlock": "Nihility",
              "Knight": "Preservation", "Priest": "Abundance", "Memory": "Remembrance", "Elation": "Elation"}
# The response's own relic "type" field, used when a relic is newer than the store data.
TYPE_SLOTS = dict(enumerate(SLOT_ORDER, start=1))

FLAT = {"HPDelta", "AttackDelta", "DefenceDelta", "SpeedDelta", "BaseSpeed"}
PROP_SHORT = {
    "HPDelta": "HP",
    "HPAddedRatio": "HP%",
    "AttackDelta": "ATK",
    "AttackAddedRatio": "ATK%",
    "DefenceDelta": "DEF",
    "DefenceAddedRatio": "DEF%",
    "SpeedDelta": "SPD",
    "CriticalChanceBase": "CRIT Rate",
    "CriticalDamageBase": "CRIT DMG",
    "StatusProbabilityBase": "Effect Hit Rate",
    "StatusResistanceBase": "Effect RES",
    "BreakDamageAddedRatioBase": "Break Effect",
    "HealRatioBase": "Outgoing Healing",
    "SPRatioBase": "Energy Regen Rate",
    "PhysicalAddedRatio": "Physical DMG",
    "FireAddedRatio": "Fire DMG",
    "IceAddedRatio": "Ice DMG",
    "ThunderAddedRatio": "Lightning DMG",
    "WindAddedRatio": "Wind DMG",
    "QuantumAddedRatio": "Quantum DMG",
    "ImaginaryAddedRatio": "Imaginary DMG",
    "ElationDamageAddedRatioBase": "Elation DMG",
}
TALENT_LABELS = ["Basic ATK", "Skill", "Ultimate", "Talent"]


def _fmt_prop(prop: str, value: float) -> Stat:
    name = PROP_SHORT.get(prop, prop)
    if prop in FLAT:
        return Stat(name, f"{value:.1f}" if prop == "SpeedDelta" and value % 1 else fmt_int(value))
    return Stat(name, fmt_pct(value))


def _norm(prop: str) -> str:
    # Relic substats in the API response drop the "Base" suffix the meta tables
    # use (CriticalChance vs CriticalChanceBase); fold them into one key.
    return prop + "Base" if prop + "Base" in PROP_SHORT else prop


def _add(bonus: dict, props: dict | None) -> None:
    for key, value in (props or {}).items():
        bonus[key] += value


def parse_character(assets: Assets, info: dict) -> CharacterBuild:
    avatar_id = str(info["avatarId"])
    char = assets.data["hsr_characters"].get(avatar_id, {})
    meta = assets.data["hsr_meta"]
    level = int(info.get("level", 1))
    promotion = str(info.get("promotion", 0))
    rank = int(info.get("rank", 0))
    name = char.get("Name") or assets.hsr_text(char.get("AvatarName", {}).get("Hash")) or f"Character {avatar_id}"
    if "{" in name:  # main character name is a {NICKNAME} placeholder
        name = "Trailblazer"
    element = char.get("Element", "")

    base = meta["avatar"].get(avatar_id, {}).get(promotion, {})
    base_hp = base.get("HPBase", 0) + base.get("HPAdd", 0) * (level - 1)
    base_atk = base.get("AttackBase", 0) + base.get("AttackAdd", 0) * (level - 1)
    base_def = base.get("DefenceBase", 0) + base.get("DefenceAdd", 0) * (level - 1)
    base_spd = base.get("SpeedBase", 0)
    bonus: dict[str, float] = defaultdict(float)
    bonus["CriticalChanceBase"] += base.get("CriticalChance", 0)
    bonus["CriticalDamageBase"] += base.get("CriticalDamage", 0)

    # Light cone
    weapon = None
    eq = info.get("equipment")
    if eq:
        tid = str(eq["tid"])
        lc_level = int(eq.get("level", 1))
        lc_rank = int(eq.get("rank", 1))
        lc = meta["equipment"].get(tid, {}).get(str(eq.get("promotion", 0)), {})
        lc_hp = lc.get("BaseHP", 0) + lc.get("HPAdd", 0) * (lc_level - 1)
        lc_atk = lc.get("BaseAttack", 0) + lc.get("AttackAdd", 0) * (lc_level - 1)
        lc_def = lc.get("BaseDefence", 0) + lc.get("DefenceAdd", 0) * (lc_level - 1)
        # The response carries the light cone's levelled base stats too, which
        # also covers light cones newer than the store data.
        lc_flat = {p.get("type"): float(p.get("value", 0)) for p in (eq.get("_flat") or {}).get("props") or []}
        lc_hp = lc_flat.get("BaseHP", lc_hp)
        lc_atk = lc_flat.get("BaseAttack", lc_atk)
        lc_def = lc_flat.get("BaseDefence", lc_def)
        base_hp += lc_hp
        base_atk += lc_atk
        base_def += lc_def
        wep = assets.data["hsr_weapons"].get(tid, {})
        path_match = wep.get("AvatarBaseType") == char.get("AvatarBaseType")
        if path_match:
            _add(bonus, meta["equipmentSkill"].get(tid, {}).get(str(lc_rank), {}).get("props"))
        weapon = Weapon(
            name=wep.get("Name")
            or assets.hsr_text(wep.get("EquipmentName", {}).get("Hash"))
            or assets.hsr_text((eq.get("_flat") or {}).get("name"))
            or f"Light Cone {tid}",
            level=lc_level,
            refinement=lc_rank,
            rarity=int(wep.get("Rarity", 0)),
            stats=[Stat("HP", fmt_int(lc_hp)), Stat("ATK", fmt_int(lc_atk)), Stat("DEF", fmt_int(lc_def))],
            icon_url=f"{SRR_IMAGES}light_cone_preview/{tid}.png",
        )

    # Traces (minor stat nodes)
    eidolon_skill_bonus: dict[int, int] = defaultdict(int)
    for rank_id in char.get("RankIDList", [])[:rank]:
        for skill_id, add in assets.data.get("hsr_ranks", {}).get(str(rank_id), {}).get("SkillAddLevelList", {}).items():
            eidolon_skill_bonus[int(skill_id) % 100] += add
    point_levels = {}
    for point in info.get("skillTreeList", []):
        pid = str(point["pointId"])
        lvl = int(point.get("level", 1))
        # Some characters' trace IDs come with an extra leading 1 (11310001 for
        # Firefly's 1310001); the store data may only know the 7-digit form.
        short = str(int(pid) % 10_000_000)
        point_levels[pid] = point_levels[short] = lvl
        tree = meta["tree"].get(pid) or meta["tree"].get(short, {})
        _add(bonus, tree.get(str(lvl), {}).get("props"))

    talents = []
    anchors = assets.data["hsr_skilltree"].get(avatar_id, {}).get("0", [])[:4]
    for label, pid in zip(TALENT_LABELS, anchors):
        lvl = point_levels.get(pid, 1)
        extra = eidolon_skill_bonus.get(int(pid) % 100, 0)
        talents.append(Stat(label, f"{lvl + extra}" + (" ★" if extra else "")))

    # Relics
    gear: list[Gear] = []
    set_counts: dict[int, int] = defaultdict(int)
    set_names: dict[int, str] = {}
    for relic in info.get("relicList", []):
        tid = str(relic["tid"])
        rmeta = assets.data["hsr_relics"].get(tid, {})
        rlevel = int(relic.get("level", 0))
        flat = relic.get("_flat") or {}
        # Enka sends the rolled values in _flat.props (main stat first, then
        # substats). The meta tables are only a fallback for older responses.
        props = [(_norm(p.get("type", "")), float(p.get("value", 0))) for p in flat.get("props") or []]
        if props:
            main_prop, main_val = props[0]
            sub_props = props[1:]
        else:
            main_def = meta["relic"]["mainAffix"].get(str(rmeta.get("MainAffixGroup")), {}).get(str(relic.get("mainAffixId")), {})
            main_prop = main_def.get("Property", "")
            main_val = main_def.get("BaseValue", 0) + main_def.get("LevelAdd", 0) * rlevel
            sub_props = []
            for sub in relic.get("subAffixList", []):
                sdef = meta["relic"]["subAffix"].get(str(rmeta.get("SubAffixGroup")), {}).get(str(sub.get("affixId")), {})
                val = sdef.get("BaseValue", 0) * sub.get("cnt", 1) + sdef.get("StepValue", 0) * (sub.get("step") or 0)
                sub_props.append((sdef.get("Property", ""), val))
        bonus[main_prop] += main_val
        subs = []
        counts = [int(sub.get("cnt", 0)) for sub in relic.get("subAffixList", [])]
        for i, (prop, val) in enumerate(sub_props):
            bonus[prop] += val
            subs.append(_fmt_prop(prop, val))
            if i < len(counts):
                subs[-1].rolls = counts[i]
        set_id = int(flat.get("setID") or rmeta.get("SetID", 0))
        set_counts[set_id] += 1
        set_names.setdefault(
            set_id, assets.hsr_text(flat.get("setName")) or assets.hsr_set_name(set_id) or f"Set {set_id}"
        )
        slot = SLOTS.get(rmeta.get("Type")) or TYPE_SLOTS.get(relic.get("type"), "?")
        gear.append(
            Gear(
                slot=slot,
                set_name=set_names[set_id],
                level=rlevel,
                rarity=int(rmeta.get("Rarity", 0)),
                main=_fmt_prop(main_prop, main_val),
                subs=subs,
                # The set's picture: its head piece, or its sphere for planar sets (ids 300 and up).
                # Pieces are numbered in slot order: head 1 ... link rope 6.
                piece_icon=f"{RELIC_ICONS}IconRelic_{set_id}_{SLOT_ORDER.index(slot) + 1}.png" if slot in SLOT_ORDER else None,
            )
        )
    gear.sort(key=lambda g: SLOT_ORDER.index(g.slot) if g.slot in SLOT_ORDER else 99)

    set_bonuses = []
    for set_id, count in sorted(set_counts.items(), key=lambda kv: -kv[1]):
        skills = meta["relic"]["setSkill"].get(str(set_id), {})
        for need in (2, 4):
            if count >= need and str(need) in skills:
                _add(bonus, skills[str(need)].get("props"))
        if count >= 4:
            set_bonuses.append(f"4pc {set_names[set_id]}")
        elif count >= 2:
            set_bonuses.append(f"2pc {set_names[set_id]}")

    calc = {"hp": base_hp, "atk": base_atk, "def": base_def, "spd": base_spd, "element": element, "bonus": dict(bonus)}
    stats = stat_lines(calc)

    icon_path = char.get("AvatarSideIconPath")
    notes = ["Stats exclude conditional buffs, like the in-game character screen."]
    if not char or not base:
        notes.insert(0, "This character is newer than the game data, so base stats are missing and totals are too low.")
    return CharacterBuild(
        game="hsr",
        character_id=avatar_id,
        name=name,
        level=level,
        rarity=int(char.get("Rarity", 0)),
        element=ELEMENTS.get(element, element),
        constellation=rank,
        icon_url=char.get("Icon") or (f"https://enka.network/ui/hsr/{icon_path}" if icon_path else None),
        stats=stats,
        talents=talents,
        weapon=weapon,
        gear=gear,
        set_bonuses=set_bonuses,
        notes=notes,
        art_url=char.get("Art") or f"{SRR_IMAGES}character_portrait/{avatar_id}.png",  # "Art": bot/unreleased.py
        # a Path newer than this table keeps its own name, so its symbol still shows once StarRailRes has it
        path_icon=f"{SRR_PATH_ICONS}{PATH_ICONS.get(path, path)}.png" if (path := char.get("AvatarBaseType")) else None,
        element_icon=f"{SRR_ELEMENT_ICONS}{element}.png" if element in ELEMENTS else None,
        cons_icons=char.get("RankIcons") or _eidolon_icons(assets, avatar_id),
        calc=calc,
    )


def maxed(assets: Assets, info: dict) -> dict:
    """The showcase entry as if the character were fully built: Lv. 80, every trace unlocked, skills at their cap
    (eidolons stay as they are). For what-if builds (bot/borrow.py, bot/optimize.py)."""
    avatar_id = str(info["avatarId"])
    short = lambda pid: str(int(pid) % 10_000_000)
    # Enhanced characters (Jingliu) have a second copy of the tree under ids with a leading 1, and the entry uses one
    # of the two: every node is counted once, under the ids the entry already uses.
    given = [int(p["pointId"]) for p in info.get("skillTreeList", [])]
    prefix = (given[0] // 10_000_000 if given else int(bool(info.get("enhancedId")))) * 10_000_000
    have = {short(p["pointId"]): int(p.get("level", 1)) for p in info.get("skillTreeList", [])}
    tree = assets.data["hsr_skilltree"].get(avatar_id, {})
    levels: dict[str, int] = {}
    for pid, cap in zip(tree.get("0", []), (6, 10, 10, 10)):
        levels[short(pid)] = max(cap, have.get(short(pid), 1))
    groups = [tree.get("0", []), *tree.get("1", []), *tree.get("2", [])]
    stat_nodes = [k for k in assets.data["hsr_meta"]["tree"] if short(k).startswith(avatar_id) and len(short(k)) == len(avatar_id) + 3]
    for pid in [*(p for group in groups for p in group), *stat_nodes, *have]:
        levels.setdefault(short(pid), have.get(short(pid), 1))
    return {**info, "level": 80, "promotion": 6,
            "skillTreeList": [{"pointId": prefix + int(pid), "level": lvl} for pid, lvl in levels.items()]}


def totals(calc: dict, bonus: dict | None = None) -> dict[str, float]:
    """HP, ATK, DEF and SPD from the base values and the collected bonuses (calc's own, or another set of them)."""
    b = defaultdict(float, calc["bonus"] if bonus is None else bonus)
    return {
        "hp": calc["hp"] * (1 + b["HPAddedRatio"]) + b["HPDelta"],
        "atk": calc["atk"] * (1 + b["AttackAddedRatio"]) + b["AttackDelta"],
        "def": calc["def"] * (1 + b["DefenceAddedRatio"]) + b["DefenceDelta"],
        "spd": (calc["spd"] + b["BaseSpeed"]) * (1 + b["SpeedAddedRatio"]) + b["SpeedDelta"],
    }


def stat_lines(calc: dict, bonus: dict | None = None) -> list[Stat]:
    """The stat list of the character screen."""
    element = calc["element"]
    bonus = defaultdict(float, calc["bonus"] if bonus is None else bonus)
    t = totals(calc, bonus)
    hp, atk, df, spd = t["hp"], t["atk"], t["def"], t["spd"]
    elem_dmg = bonus[f"{element}AddedRatio"] + bonus["AllDamageTypeAddedRatio"]
    stats = [
        Stat("HP", fmt_int(hp)),
        Stat("ATK", fmt_int(atk)),
        Stat("DEF", fmt_int(df)),
        Stat("SPD", f"{spd:.1f}"),
        Stat("CRIT Rate", fmt_pct(bonus["CriticalChanceBase"])),
        Stat("CRIT DMG", fmt_pct(bonus["CriticalDamageBase"])),
        Stat("Break Effect", fmt_pct(bonus["BreakDamageAddedRatioBase"])),
        Stat("Energy Regen Rate", fmt_pct(1 + bonus["SPRatioBase"])),
        Stat("Effect Hit Rate", fmt_pct(bonus["StatusProbabilityBase"])),
        Stat("Effect RES", fmt_pct(bonus["StatusResistanceBase"])),
    ]
    if bonus["HealRatioBase"]:
        stats.append(Stat("Outgoing Healing", fmt_pct(bonus["HealRatioBase"])))
    if elem_dmg:
        stats.append(Stat(f"{ELEMENTS.get(element, element)} DMG Boost", fmt_pct(elem_dmg)))
    if bonus["ElationDamageAddedRatioBase"]:  # Elation path (3.x) traces
        stats.append(Stat("Elation DMG Boost", fmt_pct(bonus["ElationDamageAddedRatioBase"])))
    return stats


def _eidolon_icons(assets: Assets, avatar_id: str) -> list[str]:
    """Enka's eidolon icons; characters newer than Enka's data use StarRailRes's (it names them by eidolon)."""
    ranks = assets.data.get("hsr_ranks", {})
    icons = []
    for k in range(1, 7):
        path = ranks.get(f"{avatar_id}0{k}", {}).get("IconPath")
        icons.append(f"https://enka.network/ui/hsr/{path}" if path else f"{SRR_ICONS}skill/{avatar_id}_rank{k}.png")
    return icons


def parse_profile(assets: Assets, uid: str, data: dict) -> PlayerProfile:
    detail = data.get("detailInfo", {})
    # Support characters are listed too (flagged _assist) and can repeat a
    # showcased one, so keep the first entry per character.
    seen = set()
    entries = []
    for info in detail.get("avatarDetailList", []):
        if info.get("avatarId") in seen:
            continue
        seen.add(info.get("avatarId"))
        entries.append(info)
    characters = parse_each(parse_character, assets, entries, "hsr")
    return PlayerProfile(
        game="hsr",
        uid=uid,
        nickname=detail.get("nickname", "Unknown"),
        level=int(detail.get("level", 0)),
        characters=characters,
        ttl=int(data.get("ttl", 60)),
        profile_url=f"https://enka.network/hsr/{uid}/",
        showcase_names=[c.name for c in characters],
    )
