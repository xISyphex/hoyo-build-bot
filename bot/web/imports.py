"""Relics imported from a Kelz v4 relic file (the Fribbels / Kelz relic scanners export it), kept in the session.

HoYoLAB and the Enka showcase only show the relics characters wear; a scanner's file has the whole inventory. The
file is read with bot.calc's parser one relic at a time, so one piece the parser can't read (a stat it doesn't know)
is skipped and counted instead of failing the whole file. A file that isn't a v4 export, or has no readable relic, is
refused with a message saying why.

The imported relics are merged with the session's own (bot/web/inventory.py):

* A piece both sources have counts once, as the session's (HoYoLAB/Enka are live, the file is a snapshot): the same
  set, slot, rarity, level, main stat and substats (values compared as the game shows them, one decimal), or the piece
  the file puts on a character's slot that the session shows with the same set, main stat and substat names (an
  upgrade since the scan).
* A piece the file puts on a character whose slot the session shows with another piece has moved since the scan: it
  stays in the pool, unequipped.
"""

from __future__ import annotations

import hashlib
import math
import time

from ..calc.engine import CalcError
from ..calc.relics import SUB_NAMES, Relic, parse_kelz
from ..games import starrail as sr
from .convert import NAME_KEYS

MAX_RELICS = 6000  # the game's inventory holds 2,000 (3,000 since 3.x) plus what 100+ characters wear
FLAT = {"hp", "atk", "def", "spd"}
DISPLAY = {key: name for name, key in NAME_KEYS.items()}


class ImportFailed(Exception):
    """A file that can't be imported; the message is safe to show."""


def shown(key: str, value: float) -> str:
    """A stat as the game writes it: flat stats whole (Speed with one decimal), percentages with one, rounded down."""
    eps = 1e-6
    if key == "spd":
        return f"{math.floor(value * 10 + eps) / 10:.1f}"
    if key in FLAT:
        return f"{math.floor(value + eps):,}"
    return f"{math.floor(value * 1000 + eps) / 10:.1f}%"


def _shown_number(key: str, value: float) -> float:
    return float(shown(key, value).replace(",", "").rstrip("%"))


def fingerprint(r: Relic) -> tuple:
    return (r.set_id, r.slot, r.rarity, r.level, r.main,
            tuple(sorted((k, _shown_number(k, v)) for k, v in r.subs.items())))


def _loose(r: Relic) -> tuple:
    return (r.set_id, r.slot, r.rarity, r.main, frozenset(r.subs))


def parse_file(data, assets) -> tuple[list[Relic], list[dict], list[str]]:
    """(relics, their raw entries, skipped reasons). Raises ImportFailed for a file that isn't usable at all."""
    if not isinstance(data, dict) or not isinstance(data.get("relics"), list):
        raise ImportFailed("This isn't a relic file: expected a Kelz/Fribbels scanner export (JSON with a \"relics\" list).")
    if data.get("version") != 4:
        raise ImportFailed(f"Unsupported file version {data.get('version')!r}: only version 4 exports can be imported. "
                           "Update the scanner and export again.")
    entries = data["relics"]
    if len(entries) > MAX_RELICS:
        raise ImportFailed(f"The file has {len(entries):,} relics; at most {MAX_RELICS:,} can be imported.")
    relics, raws, skipped = [], [], []
    for i, entry in enumerate(entries):
        try:
            if not isinstance(entry, dict):
                raise CalcError("not an object")
            relic = parse_kelz({"version": 4, "relics": [entry]}, assets).relics[0]
        except CalcError as exc:
            skipped.append(f"relic #{i + 1}: {str(exc).removeprefix('relic #1: ')}")
            continue
        relics.append(relic)
        raws.append(entry)
    if not relics:
        reason = f" ({skipped[0]})" if skipped else ""
        raise ImportFailed(f"No relic in the file could be read{reason}.")
    return relics, raws, skipped


def merge(imported: list[Relic], raws: list[dict], live: list[Relic]) -> tuple[list[tuple[Relic, dict]], int]:
    """The imported relics that aren't already in the session (live), with a session-wide uid and the location
    corrected for pieces that moved. Returns ([(relic, raw entry)], duplicates)."""
    exact = {fingerprint(r) for r in live}
    worn = {(r.location, r.slot): r for r in live if r.location}
    kept, dupes, seen = [], 0, set()
    for relic, raw in zip(imported, raws):
        fp = fingerprint(relic)
        if fp in exact:
            dupes += 1
            continue
        on = worn.get((relic.location, relic.slot)) if relic.location else None
        if on is not None:
            if _loose(on) == _loose(relic):
                dupes += 1  # the same piece, upgraded since the scan (or the other way round)
                continue
            relic.location = ""  # the session shows another piece there now
        digest = hashlib.sha256(repr((fp, relic.location, raw.get("_uid"))).encode()).hexdigest()[:12]
        uid = "k" + digest
        n = 1
        while uid in seen:  # two identical pieces in the inventory (possible: same rolls on two copies)
            n += 1
            uid = f"k{digest}-{n}"
        seen.add(uid)
        relic.uid = uid
        kept.append((relic, raw))
    return kept, dupes


def entry(relic: Relic, raw: dict, set_name: str, owner_name: str | None) -> dict:
    """The page's relic entry (like bot/web/inventory.relic_entry) for an imported relic."""
    rolls = {}
    for s in raw.get("substats") or []:
        key = SUB_NAMES.get(s.get("key"))
        if key and isinstance(s.get("count"), int):
            rolls[key] = s["count"]
    main_name = DISPLAY.get(relic.main, relic.main)
    if relic.main in ("hp", "atk", "def") and relic.slot not in ("Head", "Hands"):
        main_name = DISPLAY.get(relic.main + "%", main_name)
    slot_no = sr.SLOT_ORDER.index(relic.slot) + 1 if relic.slot in sr.SLOT_ORDER else 0
    return {
        "id": relic.uid, "set_id": relic.set_id, "set_name": set_name, "slot": relic.slot, "rarity": relic.rarity,
        "level": relic.level, "main": {"name": main_name, "value": shown(relic.main, relic.main_value)},
        "subs": [{"name": DISPLAY.get(k, k), "value": shown(k, v), "rolls": rolls.get(k)} for k, v in relic.subs.items()],
        "icon": f"{sr.RELIC_ICONS}IconRelic_{relic.set_id}_{slot_no}.png" if slot_no else None,
        "owner": relic.location or None, "owner_name": owner_name, "readable": True, "source": "import",
    }


def summary(kept: int, dupes: int, skipped: list[str], source: str) -> dict:
    return {"imported": kept, "duplicates": dupes, "skipped": len(skipped), "skipped_reasons": skipped[:5],
            "source": source[:60], "at": int(time.time())}
