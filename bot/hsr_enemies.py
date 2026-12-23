"""The enemies of each Star Rail endgame node, with their level and HP, for the /hsr-moc, /hsr-pf, /hsr-apoc and
/hsr-aa cards.

The seasons and their stages come from Hakushin's game data (the data behind hsr.nanoka.cc/maze); each enemy's HP
from the game's own files first (DimbreathBot/TurnBasedGameData, see hsr_gamedata), Hakushin's for an enemy, a group
or a stage those don't have. Each mode has a file per season on Hakushin:

    Memory of Chaos       hsr/<version>/en/maze/<schedule>.json    a list of floors (by maze id), Starward the last
    Pure Fiction          hsr/<version>/en/story/<schedule>.json   the same under "level"
    Apocalyptic Shadow    hsr/<version>/en/boss/<schedule>.json    a difficulty per entry under "level"
    Anomaly Arbitration   hsr/<version>/en/peak/<group>.json       "pre_level" (the knights), "boss_level" (the King)
                                                                   and "boss_config" (the King on Plight)

A floor's two halves are its "event_id_list1" / "event_id_list2" (the Starward floor has one "event_id_list"), each a
stage (the game's StageConfig row as it is, which is too big a file to fetch for these few): its id, its level, its
HP growth curve ("hard_level_group"), an HP scale ("elite_group"; Pure Fiction and Anomaly Arbitration put it on each
wave under "infinite_list", the game's StageInfiniteWaveConfig and StageInfiniteMonsterGroup) and its waves of monster
ids ("monster_list"). An enemy's HP is worked out as the game does it, and as hsr.nanoka.cc does (its function in
_app/immutable/chunks/BEQWqNLk.js, checked against its pages):

    HPBase × HPModifyRatio × EliteGroup.HPRatio × HardLevelGroup[stage group, stage level].HPRatio
           × (1 + the wave's param_list[1])          Pure Fiction / Anomaly Arbitration waves ("infinite_list")
    rounded to the nearest whole number

from MonsterTemplateConfig (HPBase) and MonsterConfig (the variant's HPModifyRatio: the stage names variants like
501402404, of template 5014024), HardLevelGroup, EliteGroup and InfiniteEliteGroup (Anomaly Arbitration's 345+), else
Hakushin's monstervalue.json (a variant not listed takes the first), HardLevelGroup.json, EliteGroup.json and
InfiniteEliteGroup.json. A number both have is the same in both (2026-12: every HPBase, HPModifyRatio and HP ratio),
but the game's files write it to 7 significant digits, so Hakushin's finer digits are kept (see finer). The elite
group is the stage's, or for a wave-based stage the last wave's; one in no table falls back to the variant's own
group, then to ×1. Pure Fiction's param_list[1] is the HPAddedRatio its wave ability
(FantasticStory_Wave_Ability_0001) gives every enemy of the wave. An enemy with several HP bars (its JsonConfig's
MaxMonsterPhase, else Hakushin's) shows its HP per bar and the bar count, like the site ("HP 6,241,196 x 2"); bars of
different size (PhaseList's PhaseMaxHPRatio) are each shown. The same files tell of a Voracity that is the enemy's
own (Anomaly Arbitration's Divine Skull of Indulgence: three bars and "Ravenous Primal Desire", with no Voracity on
the stage); the stage's is its StageInvasionConfig row (see Tables.invasion).

A node shows the enemies of its last wave (the boss wave), each kind once, on big panels, and under them every wave
with all its enemies (see stage_waves). An enemy's HP is worked out exactly as
hsr.nanoka.cc does it (its function in _app/immutable/chunks/BEQWqNLk.js, checked against its pages):

    HPBase × HPModifyRatio × EliteGroup.HPRatio × HardLevelGroup[stage group, stage level].HPRatio
           × (1 + the wave's param_list[1])          Pure Fiction / Anomaly Arbitration waves ("infinite_list")
    rounded to the nearest whole number

from monstervalue.json (HPBase, and the variant's HPModifyRatio: the stage names variants like 501402404, the
monster 5014024's; a variant not listed takes the first) and HardLevelGroup.json. The elite group is the stage's,
or for a wave-based stage the last wave's (EliteGroup.json, then InfiniteEliteGroup.json, which holds Anomaly
Arbitration's 345+); one in neither table falls back to the variant's own group, then to ×1. Pure Fiction's
param_list[1] is the HPAddedRatio its wave ability (FantasticStory_Wave_Ability_0001) gives every enemy of the wave.
A boss with several HP bars (MaxMonsterPhase) shows its HP per bar and the bar count, like the site ("HP 6,241,196
x 2"); bars of different size (PhaseList's PhaseMaxHPRatio) are each shown. A boss Hakushin gives no bars is looked up
in the game's own files (hsr_gamedata), which also tell of a Voracity that is the boss's own (Anomaly Arbitration's
Divine Skull of Indulgence: three bars and "Ravenous Primal Desire", with no Voracity on the stage).

A node's boss is the boss of its last wave (whatever its place in the line), else that wave's first elite, else its
first enemy: it comes first among the shown enemies, and its figure is the one behind the wave rows.

The data version is the site's default (the manifest's latest), then the live one.

A season's enemies never change, so each floor's are kept in hsr_enemies.json once found.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import logging
import re
import time
from pathlib import Path
from typing import Any

from .effective import HAKUSHIN
from .hsr_gamedata import GAME_DATA, GameData, TableStore
from .zzz_enemies import running, season_info

log = logging.getLogger(__name__)

PATHS = {"moc": "en/maze/{season}.json", "pf": "en/story/{season}.json", "apoc": "en/boss/{season}.json",
         "aa": "en/peak/{season}.json"}
INDEXES = {"moc": "maze.json", "pf": "maze_extra.json", "apoc": "maze_boss.json", "aa": "maze_peak.json"}  # seasons
ELATION_ICON = "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/path/Elation.png"  # the path's mark
MAX_SHOWN = 3  # enemies per node, at most
CACHE_VERSION = 13  # 13: the version of the season an enemy last came in; 12: the game's own files first
# Each Star Rail version and the day it came out (the Asia servers' date, UTC+8): the version of the season an enemy
# last came in is the one live on that season's first day. Add a line here for each new version. A date after the
# last one counts as that version for VERSION_SPAN days at most.
VERSIONS = (("1.0", "2023-04-26"), ("1.1", "2023-06-07"), ("1.2", "2023-07-19"), ("1.3", "2023-08-30"),
            ("1.4", "2023-10-11"), ("1.5", "2023-11-15"), ("1.6", "2023-12-27"), ("2.0", "2024-02-06"),
            ("2.1", "2024-03-27"), ("2.2", "2024-05-08"), ("2.3", "2024-06-19"), ("2.4", "2024-07-31"),
            ("2.5", "2024-09-10"), ("2.6", "2024-10-23"), ("2.7", "2024-12-04"), ("3.0", "2025-01-15"),
            ("3.1", "2025-02-26"), ("3.2", "2025-04-09"), ("3.3", "2025-05-21"), ("3.4", "2025-07-02"),
            ("3.5", "2025-08-13"), ("3.6", "2025-09-24"), ("3.7", "2025-11-05"), ("3.8", "2025-12-17"),
            ("4.0", "2026-02-13"), ("4.1", "2026-03-25"), ("4.2", "2026-04-22"), ("4.3", "2026-06-01"),
            ("4.4", "2026-07-15"), ("4.5", "2026-08-26"), ("4.6", "2026-09-28"), ("4.7", "2026-11-11"),
            ("4.8", "2026-12-23"))
VERSION_SPAN = 63  # a version runs six weeks, eight at most
# Anomaly Arbitration's season list has no dates: it came in 3.6 and has had one season a version since, each from
# the version's first day to the next's ("Enwreathed by the World", season 8, is 4.4's)
AA_FIRST = "3.6"
RANKS = {"BigBoss": "boss", "LittleBoss": "boss", "Elite": "elite"}  # monster.json's rank; the rest are adds
RANK_ORDER = {"boss": 0, "elite": 1, "": 2}


def rank(monster_id, names: dict) -> str:
    """"boss", "elite" or "" (an add), from monster.json."""
    return RANKS.get((names.get(str(base_id(monster_id))) or {}).get("rank"), "")


def base_id(monster_id) -> int:
    """The monster a stage's variant id belongs to: 501402404 -> 5014024 (ids of 7 digits are the monster itself)."""
    n = int(monster_id)
    return n // 100 if n >= 100_000_000 else n


def art_url(image_path: str | None) -> str | None:
    """The monster's full figure on Hakushin: SpriteOutput/MonsterFigure/Monster_5014020.png -> .../Monster_5014020.webp."""
    if not image_path:
        return None
    stem = image_path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return f"{HAKUSHIN}/assets/hsr/monsterfigure/{stem}.webp"


def icon_url(image_path: str | None) -> str | None:
    """The monster's portrait (its figure cropped to the upper body) on Hakushin, for the wave rows."""
    if not image_path:
        return None
    stem = image_path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return f"{HAKUSHIN}/assets/hsr/monstermiddleicon/{stem}.webp"


def clean(name: str | None) -> str:
    return re.sub(r"<[^>]*>|\{RUBY_[BE]#[^}]*\}", "", name or "").strip()


def _num(v, default: float = 0.0) -> float:
    """A number, written bare (Hakushin) or as {"Value": x} (the raw game files); default when it isn't one."""
    if isinstance(v, dict):
        v = v.get("Value")
    try:
        n = float(v)
    except (TypeError, ValueError):
        return default
    return n if n == n else default


def finer(game: float | None, hakushin: float | None) -> float | None:
    """The game's number, in Hakushin's finer digits when it is the same number: the game's files write a ratio to 7
    significant digits (HardLevelGroup 3 Lv 95's HPRatio 375.4385, Hakushin's 375.438496), which can put the HP 1 to
    3 off what the game shows."""
    if game is None or hakushin is None:
        return game if game is not None else hakushin
    return hakushin if abs(game - hakushin) <= 1e-6 * max(abs(game), 1.0) else game


class Tables:
    """What an enemy's HP is worked out from: the game's own tables (game, see hsr_gamedata.Excel) first, then
    Hakushin's HardLevelGroup.json, EliteGroup.json, InfiniteEliteGroup.json and monstervalue.json for what those
    don't have (each factor on its own: an enemy the game's files lack, a group they lack). A number both have and
    agree on is taken in Hakushin's finer digits (see finer)."""

    def __init__(self, hard_levels: list[dict], elite_groups: list[dict], infinite_groups: list[dict] = (),
                 values: dict | None = None):
        self.hard = {(int(r["HardLevelGroup"]), int(r["Level"])): r for r in hard_levels or ()
                     if isinstance(r, dict) and "HardLevelGroup" in r and "Level" in r}
        self.elite = {int(r["EliteGroup"]): r for r in elite_groups or () if isinstance(r, dict) and "EliteGroup" in r}
        self.infinite = {int(r["EliteGroup"]): r for r in infinite_groups or () if isinstance(r, dict) and "EliteGroup" in r}
        self.values = values or {}
        self.game = None  # the game's tables (hsr_gamedata.Excel), when had
        self.extra: dict[int, dict] = {}  # variant id -> its bars and own Voracity (see hsr_gamedata.GameData.monster)

    def _variant(self, monster_id: int) -> tuple[dict, dict] | None:
        """Hakushin's monstervalue.json entry and the variant's child (a variant not listed takes the first)."""
        value = self.values.get(str(base_id(monster_id))) or {}
        children = [c for c in value.get("child") or () if isinstance(c, dict)]
        variant = next((c for c in children if int(_num(c.get("Id"))) == monster_id), None) \
            or next((c for c in children if base_id(int(_num(c.get("Id")))) == base_id(monster_id)), None) \
            or (children[0] if children else None)
        return (value, variant) if value and variant is not None else None

    def _elite(self, groups, waves: bool) -> float:
        """The HP scale of the first of these groups any table has (the stage's / wave's, then the variant's own)."""
        game = self.game
        for g in groups:
            if not g:
                continue
            ratio = (game.elite.get(g) or (game.infinite.get(g) if waves else None)) if game else None
            row = self.elite.get(g) or (self.infinite.get(g) if waves else None)
            if ratio or row:
                return finer(ratio, _num(row.get("HPRatio"), 1) if row else None)
        return 1.0

    def wave(self, wave: dict | None) -> dict | None:
        """A Pure Fiction / Anomaly Arbitration wave as the game's files have it (its params, elite group and
        monsters), else as Hakushin has it."""
        if wave is None or not self.game:
            return wave
        found = self.game.waves.get(int(_num(wave.get("infinite_wave_id"))))
        return wave | {k: v for k, v in found.items() if v not in (None, [])} if found else wave

    def hp(self, monster_id: int, stage: dict, wave: dict | None = None) -> dict | None:
        """{"hp": per bar, "bars": count, "phases": [ratio per bar]} for this enemy in this stage (and wave, for a
        wave-based stage); None when neither the game's files nor monstervalue.json have it."""
        monster_id = int(monster_id)
        hakushin = self._variant(monster_id)
        game = self.game.hp_base(monster_id) if self.game else None
        if game is None and hakushin is None:
            return None
        waves = wave is not None
        wave = self.wave(wave)
        if game:
            base, own_group = game
            if hakushin and int(_num(hakushin[1].get("Id"))) == monster_id:  # not another variant's
                base = finer(base, _num(hakushin[0].get("HPBase")) * _num(hakushin[1].get("HPModifyRatio"), 1))
        else:
            value, variant = hakushin
            base, own_group = _num(value.get("HPBase")) * _num(variant.get("HPModifyRatio"), 1), int(_num(variant.get("EliteGroup")))
        group = int(_num((wave or {}).get("elite_group") if waves else stage.get("elite_group")))
        key = (int(_num(stage.get("hard_level_group"))), int(_num(stage.get("level"))))
        theirs = _num((self.hard.get(key) or {}).get("HPRatio"), 0) or None
        hard = finer(self.game.hard.get(key) if self.game else None, theirs) or 1.0
        hp = base * self._elite((group, own_group), waves) * hard
        if waves and isinstance(wave.get("param_list"), list):
            params = wave["param_list"]
            hp *= 1 + _num(params[1] if len(params) > 1 else None)
        own = (self.extra.get(monster_id) or {}).get("phases") or []
        if own:  # the game's own bars
            bars, phases = len(own), list(own)
        else:
            value = hakushin[0] if hakushin else {}
            bars = int(_num(value.get("MaxMonsterPhase"), 1)) or 1
            phases = [_num(p.get("PhaseMaxHPRatio", p.get("phase_max_hp_ratio")), 1)  # Hakushin writes it both ways
                      for p in value.get("PhaseList") or () if isinstance(p, dict)]
        return {"hp": int(hp + 0.5) if hp > 0 else None, "bars": max(1, bars), "phases": phases or [1.0]}

    def invasion(self, stage: dict) -> dict:
        """The stage's Voracity Corrosion: {"level", "params" (its monster_param, see voracity_extra), "monsters"
        (the corroded ids)}, or {}. The level and the corroded monsters are the game's (StageInvasionConfig), else
        Hakushin's "invasion"; the params are Hakushin's, for the same level (the game's files don't carry them)."""
        inv = stage.get("invasion") if isinstance(stage.get("invasion"), dict) else {}
        level = int(_num(inv.get("level", inv.get("Level"))))
        params = [_num(p) for p in inv.get("monster_param", inv.get("MonsterParam")) or ()]
        listed = [int(_num(m.get("monster_id", m.get("MonsterID")))) for m in inv.get("monster_list", inv.get("MonsterList")) or ()
                  if isinstance(m, dict)]
        game = self.game.invasions.get(int(_num(stage.get("stage_id")))) if self.game else None
        if game and game.get("level"):  # one the game doesn't list may just be newer than its files: Hakushin's then
            params = params if game["level"] == level else []
            level, listed = game["level"], list(game["monsters"])
        return {"level": level, "params": params, "monsters": listed} if level > 0 else {}

    def innate(self, monster_id: int) -> dict:
        """The Voracity that is the monster's own (see hsr_gamedata.gluttony), or {}."""
        own = self.extra.get(int(monster_id)) or {}
        return {k: own[k] for k in ("voracity", "corrosion", "innate") if k in own} if own.get("innate") else {}


# Finding a floor's stages ----------------------------------------------------------------------------------------


def _list(season) -> list[dict]:
    if isinstance(season, dict):
        season = season.get("level")
    return [f for f in season or () if isinstance(f, dict)]


def _first(events) -> dict | None:
    return next((e for e in events or () if isinstance(e, dict)), None)


def _waves(infinite) -> list[dict]:
    """Each wave of a Pure Fiction / Anomaly Arbitration "infinite_list", in order."""
    if not isinstance(infinite, dict):
        return []
    return [infinite[k] or {} for k in sorted(infinite, key=lambda k: int(k))]


def floor_number(name: str | None) -> int:
    """A floor's number from its name: 'Survival of the Fittest (XII)' -> 12, 'Pure Fiction (4)' / '04' -> 4."""
    if found := re.search(r"\(([IVXL]+)\)", name or ""):
        total, prev = 0, 0
        for ch in reversed(found[1]):
            v = {"I": 1, "V": 5, "X": 10, "L": 50}[ch]
            total, prev = total - v if v < prev else total + v, max(prev, v)
        return total
    digits = re.findall(r"\d+", name or "")
    return int(digits[-1]) if digits else 0


def stages(mode: str, season: Any, floor_id: str = "", floor_no: int = 0) -> dict[str, tuple[dict, list[dict]]]:
    """Node -> (its stage, each wave's elite group) for the floor HoYoLAB reported.

    Memory of Chaos / Pure Fiction / Apocalyptic Shadow: "1" and "2" for the floor's halves, "3" for Starward. The
    floor is found by its maze id, else by its number (the n-th floor that isn't Starward).
    Anomaly Arbitration: each knight's maze id and "K1".."K3" by order, the King's id and "KING", and
    "<King's id>:plight" and "PLIGHT" for the King on Plight."""
    out: dict[str, tuple[dict, list[dict]]] = {}
    if mode == "aa":
        if not isinstance(season, dict):
            return out
        for i, level in enumerate(x for x in season.get("pre_level") or () if isinstance(x, dict)):
            if stage := _first(level.get("event_id_list")):
                out[str(level.get("id"))] = out[f"K{i + 1}"] = (stage, _waves(level.get("infinite_list")))
        king = season.get("boss_level") or {}
        if stage := _first(king.get("event_id_list")):
            out[str(king.get("id"))] = out["KING"] = (stage, _waves(king.get("infinite_list")))
        plight = season.get("boss_config") or {}
        if stage := _first(plight.get("event_id_list")):
            out[f"{king.get('id')}:plight"] = out["PLIGHT"] = (stage, _waves(plight.get("infinite_list")))
        return out
    floors = _list(season)
    halves = [f for f in floors if f.get("event_id_list1") or f.get("event_id_list2")]
    floor = next((f for f in halves if floor_id and str(f.get("id")) == str(floor_id)), None)
    if floor is None and 0 < floor_no <= len(halves):
        floor = halves[floor_no - 1]
    if floor is not None:
        for node in ("1", "2"):
            if stage := _first(floor.get(f"event_id_list{node}")):
                out[node] = (stage, _waves(floor.get(f"infinite_list{node}")))
    starward = next((f for f in floors if f.get("event_id_list")), None)  # the one floor with a single stage
    if starward and (stage := _first(starward.get("event_id_list"))):
        out["3"] = (stage, _waves(starward.get("infinite_list")))
    return out


def _lineup(wave: dict) -> list[int]:
    """A wave's monster ids in the order they stand ("monster0", "monster1", ...), repeats kept."""
    return [int(wave[k]) for k in sorted(wave, key=lambda k: int(re.sub(r"\D", "", k) or 0)) if wave[k]]


def shown_ids(stage: dict, names: dict | None = None) -> list[int]:
    """The enemies a node shows: its last wave's, each kind once, its boss first, then its elites, then the rest, each
    in the order they stand (Anomaly Arbitration's Knight I has the elite "Shell of Faded Rage" before Sam)."""
    waves = [w for w in stage.get("monster_list") or () if isinstance(w, dict) and w]
    if not waves:
        return []
    ids = list(dict.fromkeys(_lineup(waves[-1])))
    return sorted(ids, key=lambda m: RANK_ORDER[rank(m, names or {})])[:MAX_SHOWN]


def stage_waves(stage: dict, waves: list[dict], names: dict, tables: Tables) -> list[dict]:
    """Every wave of a stage, in order, as {"enemies": [...], "endless": bool}. A wave's enemies are those standing
    at its start ("monster_list") and, for a wave-based stage (Pure Fiction, Anomaly Arbitration), those its
    "infinite_list" wave sends in ("monster_group_id_list": Pure Fiction's adds keep coming from it, "endless"), each
    kind (variant id) once: {"id", "name", "rank" ("boss", "elite" or "" for an add), "icon", "count" (how many stand
    at the start, 0 for one that only comes in later), "level", "hp", "bars", "phases"}, and Voracity as for the boss
    (see voracity). HP is worked out with that wave's elite group and HP bonus. A monster without a figure (Pure
    Fiction's "Fictional Ensemble", the unseen spawner) is left out. Enemies the stage's Voracity Corrosion lists that
    stand in no wave are the boss's summons (Apocalyptic Shadow's "Daybreak Squadron"): they join the last wave with
    "summon" set."""
    lineups = [_lineup(w) for w in stage.get("monster_list") or () if isinstance(w, dict) and w]
    corroded = tables.invasion(stage).get("monsters") or []
    waves = [tables.wave(w) for w in waves]
    count = max(len(lineups), len(waves))
    pools = [[int(_num(m)) for m in (waves[min(i, len(waves) - 1)] if waves else {}).get("monster_group_id_list") or ()
              if _num(m)] for i in range(count)]
    seen = {base_id(m) for ids in lineups + pools for m in ids}
    summons = [m for m in dict.fromkeys(corroded) if m and base_id(m) not in seen]
    out = []
    for i in range(count):
        on = lineups[i] if i < len(lineups) else []
        wave = waves[min(i, len(waves) - 1)] if waves else None
        pool = pools[i]
        foes = []
        for mid in dict.fromkeys(on + pool + (summons if i == count - 1 else [])):
            info = names.get(str(base_id(mid))) or {}
            if info.get("icon") and "MonsterFigure" not in info["icon"]:
                continue
            worked = tables.hp(mid, stage, wave) or {}
            phases = worked.get("phases") or [1.0]
            foes.append({"id": mid, "name": clean(info.get("en")), "rank": rank(mid, names),
                         "icon": icon_url(info.get("icon")), "count": on.count(mid), "level": int(_num(stage.get("level"))),
                         "hp": worked.get("hp"), "bars": worked.get("bars", 1),
                         "phases": phases if len(phases) > 1 and len(set(phases)) > 1 else [],
                         "summon": mid in summons and mid not in on + pool}
                        | (voracity(mid, stage, tables) or voracity(base_id(mid), stage, tables) or tables.innate(mid)))
        if foes:
            out.append({"enemies": foes, "endless": len(pool) > len(on)})
    return out


def floor_waves(mode: str, season: Any, names: dict, tables: Tables, floor_id: str = "",
                floor_no: int = 0) -> dict[str, list[dict]]:
    """Node -> its waves (see stage_waves and stages)."""
    built: dict[int, list[dict]] = {}
    return {node: built.setdefault(id(stage), stage_waves(stage, waves, names, tables))
            for node, (stage, waves) in stages(mode, season, floor_id, floor_no).items()}


def enemy(monster_id: int, stage: dict, waves: list[dict], names: dict, tables: Tables) -> dict:
    """One enemy as the card shows it: {"id", "name", "level", "hp", "bars", "phases", "art", "rank"} (hp None when it
    can't be worked out), with its Voracity: the stage's (see voracity), else its own (Tables.innate). It stands in the stage's last wave, so for a wave-based stage that wave's elite group and HP
    bonus apply."""
    info = names.get(str(base_id(monster_id))) or {}
    count = len([w for w in stage.get("monster_list") or () if w])
    wave = waves[min(count, len(waves)) - 1] if waves else None
    worked = tables.hp(monster_id, stage, wave) or {}
    phases = worked.get("phases") or [1.0]
    out = {"id": monster_id, "name": clean(info.get("en")), "level": int(_num(stage.get("level"))),
           "hp": worked.get("hp"), "bars": worked.get("bars", 1),
           "phases": phases if len(phases) > 1 and len(set(phases)) > 1 else [], "art": art_url(info.get("icon")),
           "rank": rank(monster_id, names)}
    return out | (voracity(monster_id, stage, tables) or tables.innate(monster_id))


def voracity(monster_id: int, stage: dict, tables: Tables | None = None) -> dict:
    """Voracity Corrosion on this enemy: the stage's (see Tables.invasion) lists the corroded enemies by id.
    {"voracity": its monster_param (see voracity_extra), "corrosion": level}, only the level when the params aren't
    known, or {} when it isn't corroded."""
    inv = (tables or Tables([], [])).invasion(stage)
    if not inv or int(monster_id) not in inv["monsters"]:
        return {}
    return {"voracity": inv["params"], "corrosion": inv["level"]} if len(inv["params"]) >= 5 else {"corrosion": inv["level"]}


# How much extra HP Voracity Corrosion gives an enemy, for Elation DMG and for any other DMG, as the game works it
# out (DimbreathBot/TurnBasedGameData). The stage ability ChallengePeakBattle_GluttonyAbility_LV<n> hands each
# corroded monster's own invasion params (the season file's invasion.monster_param, not the maze buff's
# maze_buff_param) to the monster modifier MCommon_Gluttony_LV<n> (Config/ConfigGlobalModifier/
# GlobalModifier_Common_Gluttony.json) as MDF_Param1..5, here p[0]..p[4]:
#   - Once in its last HP bar, the enemy can't be brought below 0 HP. The first time it gets there, its Max HP becomes
#     HealR x that bar's Max HP and it heals to full. HealR = p[1] for an enemy with one bar, p[4] for one with
#     several.
#   - From then on, each hit's HP loss (after DEF, RES and so on) takes CR times as much again, and that extra share
#     of Max HP is "suppressed" for good. CR = p[3] for Elation DMG and p[2] for any other (Lv 1 and 2 have no
#     Elation branch: p[2] for both).
#   - Each time it reaches 0 HP again, it heals back to its unsuppressed Max HP, until the suppressed share reaches
#     p[0]; then the lock is lifted and it can be defeated.
# So after n refills the suppressed share is s_n = 1 - (1 + CR)^-n, n is the smallest n >= 1 with s_n >= p[0], and
# the extra HP is HealR x M x s_n / CR, M being the last bar's Max HP (its phase multiplier included). This matches
# the community table "多血条4级贪饕污染削弱 v3" (by 析构万理的发条公主 & Ripple of CyrLeaks) for multi-bar enemies:
#   Lv 2 +36% / +36%,  Lv 3 +36% / +108%,  Lv 4 +56.25% / +157.5% (Elation / other DMG)
# and gives one-bar enemies Lv 2 +20% / +20%, Lv 3 +20% / +60%, Lv 4 +37.5% / +105%. It's a floor: DMG past 0 HP in
# one attack is lost, as the refill only comes at the end of the attack.


def _voracity_share(params: list[float], heal: float, rate: float) -> float:
    """The extra HP as a share of the last bar's Max HP for one conversion rate (see above)."""
    if rate <= 0:
        return 0.0
    suppressed, refills = 0.0, 0
    while suppressed < params[0] - 1e-12 and refills < 100:  # 100: a p[0] of 1 or more is never reached
        suppressed, refills = 1 - (1 + rate) ** -(refills + 1), refills + 1
    return round(heal * suppressed / rate, 10)


def voracity_extra(hp: int, bars: int, phases: list[float], params: list[float], level: int) -> list[tuple[int, float]]:
    """The extra HP Voracity gives an enemy (see above): [(HP, share) for Elation DMG, (HP, share) for any other DMG],
    as shares of its last bar's HP; [] when it isn't corroded. hp is per bar, params its monster_param."""
    if not hp or len(params) < 5:
        return []
    last = hp * (phases[-1] if phases else 1)
    heal = params[4] if bars > 1 else params[1]
    elation = params[3] if level >= 3 else params[2]
    shares = [_voracity_share(params, heal, rate) for rate in (elation, params[2])]
    return [(round(last * share), share) for share in shares]


def floor_enemies(mode: str, season: Any, names: dict, tables: Tables, floor_id: str = "",
                  floor_no: int = 0) -> dict[str, list[dict]]:
    """Node -> its enemies (see stages for the node keys). names: Hakushin's monster.json (names and pictures)."""
    built: dict[int, list[dict]] = {}  # a stage named twice (Anomaly Arbitration: by maze id and by place) shares one list
    return {node: built.setdefault(id(stage), _tagged([enemy(i, stage, waves, names, tables) for i in shown_ids(stage, names)], stage, tables))
            for node, (stage, waves) in stages(mode, season, floor_id, floor_no).items()}


def _tagged(foes: list[dict], stage: dict, tables: Tables | None = None) -> list[dict]:
    """When the node has Voracity Corrosion but none of its shown enemies carries it (Pure Fiction corrodes only the
    adds around the boss), its boss still gets the level, with no params: the card then draws only the
    "VORACITY LV n" tag and no extra-HP lines."""
    level = (tables or Tables([], [])).invasion(stage).get("level") or 0
    if foes and level > 0 and not any(f.get("corrosion") for f in foes):
        foes[0]["corrosion"] = level
    return foes


# The last time a boss appeared -----------------------------------------------------------------------------------
#
# "Last time" is the most recent earlier season of the same mode in which the same enemy stood in the same place: the
# same floor / difficulty number (Memory of Chaos XII, Pure Fiction / Apocalyptic Shadow's top one) or that season's
# Starward stage, and for Anomaly Arbitration the same slot (any knight, the King, the King on Plight). The same
# variant id is looked for first, then the same monster, then the same name. HP is compared per bar when both
# appearances have the same bars, else as the total of all bars.


def floor_position(mode: str, season: Any, floor_id: str = "", floor_no: int = 0) -> int:
    """Which floor (1 = the first that isn't Starward) the reported floor is in this season file; 0 if none."""
    if mode == "aa":
        return 0
    halves = [f for f in _list(season) if f.get("event_id_list1") or f.get("event_id_list2")]
    for i, f in enumerate(halves, 1):
        if floor_id and str(f.get("id")) == str(floor_id):
            return i
    return floor_no if 0 < floor_no <= len(halves) else 0


def node_slot(mode: str, node: str) -> str:
    """Where a node's enemies stand, for finding them in an earlier season: "floor", "starward", "knight", "king",
    "plight"."""
    if mode == "aa":  # by place only: the same stages under their maze ids share these lists
        return {"KING": "king", "PLIGHT": "plight", "K1": "knight", "K2": "knight", "K3": "knight"}.get(node, "")
    return "starward" if node == "3" else "floor"


def season_slots(mode: str, season: Any, names: dict, tables: Tables, position: int) -> dict[str, list[dict]]:
    """Slot -> the enemies shown there in one season (see node_slot), for the floor at this position."""
    out: dict[str, list[dict]] = {}
    for node, enemies in floor_enemies(mode, season, names, tables, "", position).items():
        if slot := node_slot(mode, node):
            out.setdefault(slot, []).extend(enemies)
    return out


def _total(e: dict) -> float:
    """All of an enemy's HP bars together."""
    phases = e.get("phases") or []
    return (e.get("hp") or 0) * (sum(phases) if phases else (e.get("bars") or 1))


def hp_change(now: dict, before: dict) -> float | None:
    """How much more HP (in %) the enemy has now than before: per bar when both have the same bars, else in all."""
    same = (now.get("bars") or 1) == (before.get("bars") or 1) and (now.get("phases") or []) == (before.get("phases") or [])
    a, b = (now.get("hp"), before.get("hp")) if same else (_total(now), _total(before))
    return (a / b - 1) * 100 if a and b else None


def last_seen(enemy_: dict, slot: str, history: list[tuple[str, str, dict[str, list[dict]]]]) -> tuple[str, str, dict] | None:
    """The latest earlier appearance of this enemy in this slot: (season id, season name, that enemy). history:
    (season id, name, its slots) newest first."""
    tests = (lambda e: e.get("id") == enemy_.get("id"),
             lambda e: base_id(e.get("id") or 0) == base_id(enemy_.get("id") or 0),
             lambda e: e.get("name") and e.get("name") == enemy_.get("name"))
    for season_id, name, slots in history:
        candidates = slots.get(slot) or []
        for test in tests:
            if match := next((e for e in candidates if test(e) and e.get("hp")), None):
                return season_id, name, match
    return None


def game_version(day: str) -> str:
    """The Star Rail version live on this day ('2026-07-20' -> '4.4'); empty when it's unknown (before 1.0, or past
    the last listed version's span)."""
    try:
        d = dt.date.fromisoformat(str(day or "")[:10])
    except ValueError:
        return ""
    starts = [(v, dt.date.fromisoformat(s)) for v, s in VERSIONS]
    live = [(v, s) for v, s in starts if s <= d]
    if not live or (live[-1] == starts[-1] and (d - live[-1][1]).days >= VERSION_SPAN):
        return ""
    return live[-1][0]


def season_version(mode: str, season_id, entry) -> str:
    """The version a season ran in: the one live on its first day ("begin" in its season list entry), for Anomaly
    Arbitration counted from AA_FIRST (see there); empty when it isn't known."""
    if mode == "aa":
        try:
            n = int(season_id)
        except (TypeError, ValueError):
            return ""
        names = [v for v, _ in VERSIONS]
        i = names.index(AA_FIRST) + n - 1
        return names[i] if n >= 1 and i < len(names) else ""
    return game_version(entry.get("begin") or "") if isinstance(entry, dict) else ""


def add_changes(mode: str, found: dict[str, list[dict]], history: list[tuple[str, str, dict[str, list[dict]]]],
                versions: dict[str, str] | None = None) -> None:
    """Notes on each enemy its HP change since it last appeared ("change", %, "prev_season", that season's name, and
    "prev_version", the version it ran in, from versions: season id -> version, when known)."""
    for node, enemies in found.items():
        slot = node_slot(mode, node)
        for e in enemies if slot else ():
            if seen := last_seen(e, slot, history):
                change = hp_change(e, seen[2])
                if change is not None:
                    e["change"], e["prev_season"], e["prev_season_id"] = round(change, 4), seen[1], seen[0]
                    e["prev_version"] = (versions or {}).get(str(seen[0]), "")


def earlier_seasons(index: dict, season, more_names: tuple[dict, ...] = ()) -> list[tuple[str, str]]:
    """The seasons before this one in a Hakushin season list (maze.json etc.), newest first, as (id, English name).
    A name missing there is taken from more_names (the same list of other versions), else left empty. For 4-digit
    ids only ids of 4 digits count (Memory of Chaos's old 3-digit ids were another mode)."""
    try:
        now = int(season)
    except (TypeError, ValueError):
        return []

    def english(entry) -> str:
        return clean(entry.get("en")) if isinstance(entry, dict) and entry.get("en") else ""

    out = []
    for key, entry in (index or {}).items():
        key = str(key)
        if not key.isdigit() or (len(str(now)) >= 4 and len(key) != len(str(now))) or int(key) >= now:
            continue
        name = english(entry) or next(filter(None, (english((m or {}).get(key)) for m in more_names)), "")
        out.append((int(key), str(key), re.sub(r"\s*\(\s*\d+(\.\d+)?\s*\)\s*$", "", name)))
    return [(k, n) for _, k, n in sorted(out, reverse=True)]


class HsrEnemies:
    def __init__(self, cache_dir: str | Path):
        self.path = Path(cache_dir) / "hsr_enemies.json"
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        # floors found by an older way of working HP out are found again
        self.known: dict[str, dict[str, list[dict]]] = saved.get("floors", {}) if saved.get("version") == CACHE_VERSION else {}
        self.missed: dict[str, float] = {}  # floor -> when Hakushin last didn't know it (asked again after an hour)
        self.partial: dict[str, dict[str, list[dict]]] = {}  # floors found with an HP missing, until asked again
        self.tables: dict[str, tuple[Tables, dict]] = {}  # version -> its HP tables and monster.json (the last one read)
        self.game = TableStore(cache_dir)  # the game's own tables (see hsr_gamedata), on disk under CACHE_DIR
        self.extra: dict[int, dict] = {}  # variant id -> its bars and own Voracity from the game's files (see _own)
        self.extra_from = None  # the game tables self.extra was read with (read again when they're fetched again)
        # past seasons' enemies by slot, "mode/season/floor" -> {slot: [enemy]} ({} when that season had no such floor)
        self.seasons_path = Path(cache_dir) / "hsr_seasons.json"
        try:
            saved = json.loads(self.seasons_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        self.seasons: dict[str, dict[str, list[dict]]] = saved.get("seasons", {}) if saved.get("version") == CACHE_VERSION else {}

    async def _find(self, session, mode: str, season: str, floor: str, floor_no: int) -> dict[str, list[dict]]:
        async def get(path: str):
            async with session.get(f"{HAKUSHIN}/{path}") as resp:
                return await resp.json(content_type=None) if resp.status == 200 else None

        manifest = await get("manifest.json") or {}
        hsr = manifest.get("hsr") or {}
        versions = list(dict.fromkeys(filter(None, (hsr.get("latest"), hsr.get("live")))))
        for version in versions:  # the site's default first
            data = await get(f"hsr/{version}/" + PATHS[mode].format(season=season))
            if not data:
                continue
            found = stages(mode, data, floor, floor_no)
            if not found:
                continue
            if version not in self.tables:
                files = ("HardLevelGroup", "EliteGroup", "InfiniteEliteGroup", "monstervalue", "monster")
                hard, elite, infinite, values, names = await asyncio.gather(*(get(f"hsr/{version}/{n}.json") for n in files))
                self.tables = {version: (Tables(hard or [], elite or [], infinite or [], values or {}), names or {})}
            tables, names = self.tables[version]
            complete = await self._own(session, mode, data, tables, floor, floor_no)
            out = floor_enemies(mode, data, names, tables, floor, floor_no)
            waves = floor_waves(mode, data, names, tables, floor, floor_no)
            try:
                others = [v for v in versions if v != version]
                await asyncio.wait_for(self._history(get, [version, *others], mode, season, data, floor, floor_no, out,
                                                     session), 45)
                out["_history"] = []  # looked back all the way (kept, so it isn't done again)
            except Exception as exc:
                log.info("No full %s history for %s: %s", mode, season, exc)
            return out | {"_waves": waves} | ({} if complete else {"_partial": True})
        return {}

    async def _fetch(self, session, path: str) -> bytes | None:
        async with session.get(f"{GAME_DATA}/{path}") as resp:
            return await resp.read() if resp.status == 200 else None

    async def _own(self, session, mode: str, data, tables: Tables, floor: str = "", floor_no: int = 0,
                   position: int | None = None) -> bool:
        """Has the game's own tables ready in tables.game (see hsr_gamedata) and looks up every enemy of the floor
        (or, with position, of the floor at that place and Starward) in the game's files for its bars and own
        Voracity, into self.extra. False when those files couldn't be had: the HP is then Hakushin's, and the floor
        is asked for again."""
        try:
            excel = await self.game.get(lambda path: self._fetch(session, path))
        except Exception as exc:
            log.info("No game data tables: %s", exc)
            excel = None
        tables.game = excel
        if excel is not self.extra_from:
            self.extra, self.extra_from = {}, excel
        tables.extra = self.extra
        if excel is None:
            return False
        found = stages(mode, data, floor, floor_no) if position is None else stages(mode, data, "", position)
        ids = set()
        for stage, waves in found.values():
            waves = [tables.wave(w) for w in waves]
            for m in [m for w in stage.get("monster_list") or () if isinstance(w, dict) for m in _lineup(w)] \
                    + [int(_num(m)) for w in waves for m in w.get("monster_group_id_list") or ()] \
                    + list(tables.invasion(stage).get("monsters") or ()):
                if m and int(m) not in self.extra:
                    ids.add(int(m))
        if not ids:
            return True

        async def get(path: str):
            async with session.get(f"{GAME_DATA}/{path}") as resp:
                return await resp.json(content_type=None) if resp.status == 200 else None

        looked = await GameData(excel, get).monsters(sorted(ids))
        if looked is None:
            return False
        self.extra.update(looked)
        return True

    async def _history(self, get, versions: list[str], mode: str, season: str, data, floor: str, floor_no: int,
                       found: dict[str, list[dict]], session=None) -> None:
        """Looks back through the mode's earlier seasons, newest first, until every shown enemy's last appearance
        is found (or there are none left), and notes each one's HP change (see add_changes)."""
        version = versions[0]  # the one the floor was found in; the others only for season names
        tables, names = self.tables[version]
        position = floor_position(mode, data, floor, floor_no)
        wanted = {e.get("id") for n, es in found.items() if node_slot(mode, n) for e in es}
        history: list[tuple[str, str, dict[str, list[dict]]]] = []
        indexes = [await get(f"hsr/{v}/{INDEXES[mode]}") or {} for v in versions]
        ran_in: dict[str, str] = {}  # season id -> the version it ran in
        for past, name in earlier_seasons(indexes[0], season, tuple(indexes[1:])):
            ran_in[past] = next(filter(None, (season_version(mode, past, (i or {}).get(past)) for i in indexes)), "")
            key = f"{mode}/{past}/{position}"
            if key not in self.seasons:
                past_data = await get(f"hsr/{version}/" + PATHS[mode].format(season=past))
                if past_data and session is not None:  # its enemies' bars from the game's files too
                    await self._own(session, mode, past_data, tables, position=position)
                self.seasons[key] = season_slots(mode, past_data, names, tables, position) if past_data else {}
                self._save_seasons()
            history.append((past, name, self.seasons[key]))
            add_changes(mode, found, history, ran_in)
            if all(any(e.get("id") == i and "change" in e for es in found.values() for e in es) for i in wanted):
                return

    def _save_seasons(self) -> None:
        try:
            self.seasons_path.parent.mkdir(parents=True, exist_ok=True)
            self.seasons_path.write_text(json.dumps({"version": CACHE_VERSION, "seasons": self.seasons}), encoding="utf-8")
        except OSError:
            log.exception("Could not save %s", self.seasons_path)

    async def current_season(self, session, mode: str, now) -> dict | None:
        """The season running at now (the server's clock, naive), from the season list (the live data's, then the
        latest's), for a record HoYoLAB sent without one (see records.set_season); None when it isn't known
        (Anomaly Arbitration's list has no dates)."""
        if mode not in INDEXES or mode == "aa":
            return None
        try:
            async with session.get(f"{HAKUSHIN}/manifest.json") as resp:
                manifest = await resp.json(content_type=None) if resp.status == 200 else {}
            hsr = (manifest or {}).get("hsr") or {}
            for version in dict.fromkeys(filter(None, (hsr.get("live"), hsr.get("latest")))):
                async with session.get(f"{HAKUSHIN}/hsr/{version}/{INDEXES[mode]}") as resp:
                    index = await resp.json(content_type=None) if resp.status == 200 else {}
                if found := running(index, now):
                    info = season_info(*found)
                    info["name"] = re.sub(r"\s*\(\s*\d+(\.\d+)?\s*\)\s*$", "", info["name"])
                    return info
        except Exception as exc:
            log.info("No %s season list: %s", mode, exc)
        return None

    async def enemies(self, session, mode: str, season, floor="", floor_no: int = 0) -> dict[str, list[dict]]:
        """Node -> its enemies for this floor (empty when Hakushin doesn't know it), and under "_waves" node -> its
        waves (see stage_waves)."""
        if mode not in PATHS or not season or (mode != "aa" and not (floor or floor_no)):
            return {}
        key = f"{mode}/{season}/{floor or floor_no}" if mode != "aa" else f"aa/{season}"
        if key not in self.known and (key not in self.missed or time.monotonic() - self.missed[key] >= 3600):
            try:
                found = await asyncio.wait_for(self._find(session, mode, str(season), str(floor or ""), floor_no), 60)
            except Exception as exc:
                log.info("No %s enemies for %s: %s", mode, key, exc)
                found = {}
            looked_back = found.pop("_history", None) is not None
            looked_back = not found.pop("_partial", False) and looked_back  # the game's files not had: ask again
            waves = found.get("_waves") or {}
            shown = [e for n, es in found.items() if n != "_waves" for e in es]
            in_waves = [e for ws in waves.values() for w in ws for e in w.get("enemies") or ()]
            if shown and looked_back and all(e.get("hp") for e in shown + in_waves):
                self.known[key] = found
                try:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    self.path.write_text(json.dumps({"version": CACHE_VERSION, "floors": self.known}), encoding="utf-8")
                except OSError:
                    log.exception("Could not save %s", self.path)
            else:  # nothing, an HP missing (a monster file wasn't there yet) or no full history: ask again in an hour
                self.missed[key] = time.monotonic()
                if found:
                    self.partial[key] = found
        return self.known.get(key) or self.partial.get(key, {})
