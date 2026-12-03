"""The session's relics in the damage engine's format (bot.calc.Relic).

Every relic the page lists comes from a CharacterBuild's gear (bot/web/inventory.py), whether the build was read from
the Enka showcase or from HoYoLAB. Their stats are display text ("62.4%", "6.6"), so the exact values are put back
together:

* Main stat: the game's main stat table for the rarity, slot and level (BaseValue + LevelAdd x level), like Fribbels.
* Substats: the showcase entry's own values when the build has one (Enka sends them unrounded in ``_flat.props``);
  otherwise (HoYoLAB) from the roll count both sources give: value = rolls x BaseValue + step x StepValue, with the
  step (0..2 per roll) that comes closest to the shown value. That keeps Speed's hidden decimals. With no roll count
  the shown value is used as it is.

A relic the source shows without stats (HoYoLAB's hidden details) or with a stat the engine can't wear is skipped.
"""

from __future__ import annotations

import re

from ..calc.engine import CalcError
from ..calc.relics import ALLOWED_MAINS, PROP_OF, SLOTS, SUB_KEYS, Relic, main_value
from ..games import starrail as sr
from ..models import CharacterBuild, Gear, Stat

# Gear stat names (bot/games/starrail.py PROP_SHORT, HoYoLAB's after bot/hoyolab.py) -> engine stat key
NAME_KEYS = {
    "HP": "hp", "ATK": "atk", "DEF": "def", "SPD": "spd", "HP%": "hp%", "ATK%": "atk%", "DEF%": "def%",
    "SPD%": "spd%", "CRIT Rate": "cr", "CRIT DMG": "cd", "Effect Hit Rate": "ehr", "Effect RES": "res",
    "Break Effect": "be", "Outgoing Healing": "ohb", "Energy Regen Rate": "err",
    "Physical DMG": "dmg_physical", "Fire DMG": "dmg_fire", "Ice DMG": "dmg_ice", "Lightning DMG": "dmg_lightning",
    "Wind DMG": "dmg_wind", "Quantum DMG": "dmg_quantum", "Imaginary DMG": "dmg_imaginary",
}
KEY_OF_PROP = {prop: key for key, prop in PROP_OF.items()}
FLAT_KEYS = {"hp", "atk", "def", "spd"}


def _number(text: str) -> float:
    found = re.search(r"-?\d[\d,]*(?:\.\d+)?", text or "")
    if not found:
        raise ValueError(f"no number in {text!r}")
    return float(found.group(0).replace(",", ""))


def stat_key(stat: Stat, slot: str | None = None) -> str | None:
    """The engine key of a gear line. A percent line named like a flat stat ("HP" with "6.9%") is the percent one;
    a main stat on Head/Hands is always flat."""
    name = stat.name.strip()
    pct = stat.value.strip().endswith("%")
    if name in ("HP", "ATK", "DEF") and pct and slot not in ("Head", "Hands"):
        name += "%"
    return NAME_KEYS.get(name)


def stat_value(stat: Stat, key: str) -> float:
    value = _number(stat.value)
    return value if key in FLAT_KEYS else value / 100


def sub_from_rolls(meta: dict, rarity: int, key: str, shown: float, rolls: int) -> float:
    """The exact substat value of `rolls` rolls closest to the shown (rounded) value."""
    group = meta.get("relic", {}).get("subAffix", {}).get(str(rarity), {})
    entry = next((e for e in group.values() if e.get("Property") == PROP_OF[key]), None)
    if entry is None or rolls < 1:
        return shown
    base, step = float(entry["BaseValue"]), float(entry["StepValue"])
    candidates = [rolls * base + s * step for s in range(0, 2 * rolls + 1)]
    best = min(candidates, key=lambda v: abs(v - shown))
    # a shown value no roll count explains (another rarity's table, a misread line) is kept as shown
    tolerance = 0.6 if key in FLAT_KEYS else 0.0006
    return best if abs(best - shown) <= max(tolerance, step / 2) else shown


def _raw_subs(raw_relic: dict) -> dict[str, float] | None:
    """Exact substats from a showcase relic's _flat.props (main stat first), or None."""
    props = (raw_relic.get("_flat") or {}).get("props") or []
    if len(props) < 1:
        return None
    subs: dict[str, float] = {}
    for p in props[1:]:
        key = KEY_OF_PROP.get(sr._norm(str(p.get("type", ""))))
        if key is None:
            return None
        subs[key] = subs.get(key, 0.0) + float(p.get("value", 0))
    return subs


def raw_relics_by_slot(build: CharacterBuild, assets) -> dict[str, dict]:
    """The showcase entry's relics by slot (Enka builds only; HoYoLAB's bare entry has none)."""
    out = {}
    store = assets.data.get("hsr_relics", {})
    for relic in (build.raw or {}).get("relicList") or []:
        meta = store.get(str(relic.get("tid")), {})
        slot = sr.SLOTS.get(meta.get("Type")) or sr.TYPE_SLOTS.get(relic.get("type"))
        if slot:
            out[slot] = relic
    return out


def gear_relic(assets, gear: Gear, uid: str, owner: str, set_id: str | None, raw: dict | None = None) -> Relic | None:
    """One gear piece as an engine Relic, or None when it can't be read (no stats shown, unknown set or stat)."""
    if gear.slot not in SLOTS or not set_id or not gear.subs and gear.main.name == gear.slot:
        return None
    meta = assets.data.get("hsr_meta", {})
    main = stat_key(gear.main, gear.slot)
    if main not in ALLOWED_MAINS[gear.slot]:
        return None
    rarity = max(2, min(5, int(gear.rarity or 5)))
    level = max(0, min(15, int(gear.level or 0)))
    try:
        value = main_value(meta, rarity, gear.slot, main, level)
    except CalcError:
        value = stat_value(gear.main, main)
    subs = _raw_subs(raw) if raw is not None else None
    if subs is not None and (set(subs) != {stat_key(s) for s in gear.subs} or int(raw.get("level", -1)) != level):
        subs = None  # the showcase entry is of another piece (HoYoLAB's newer gear on an Enka build): use the shown lines
    if subs is None:
        subs = {}
        for s in gear.subs:
            key = stat_key(s)
            if key not in SUB_KEYS:
                return None
            shown = stat_value(s, key)
            subs[key] = subs.get(key, 0.0) + sub_from_rolls(meta, rarity, key, shown, int(s.rolls or 0))
    elif any(k not in SUB_KEYS for k in subs):
        return None
    relic = Relic(uid=uid, set_id=str(set_id), slot=gear.slot, rarity=rarity, level=level, main=main, main_value=value,
                  subs=subs, location=owner)
    try:
        relic.validate()
    except CalcError:
        return None
    return relic


def session_relics(assets, builds: list[CharacterBuild], ids: dict[int, str], set_id_of) -> list[Relic]:
    """Every readable relic the builds wear, with the page's relic ids as uids (ids: id(gear) -> relic id) and the
    wearer's character id as location. set_id_of(name) -> set id."""
    out = []
    for build in builds:
        raw = raw_relics_by_slot(build, assets)
        for gear in build.gear:
            rid = ids.get(id(gear))
            if rid is None:
                continue
            relic = gear_relic(assets, gear, rid, build.character_id, set_id_of(gear.set_name), raw.get(gear.slot))
            if relic is not None:
                out.append(relic)
    return out
