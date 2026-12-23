"""A Star Rail enemy's HP and Voracity read from the game's own files (DimbreathBot/TurnBasedGameData), the default
source hsr_enemies works from; Hakushin's copies (static.nanoka.cc) are used for an enemy or a stage these files don't
have (a season or enemy newer than them) or when they can't be had.

The tables, kept on disk under CACHE_DIR/hsr_gamedata and fetched again when 12 hours old (the copy on disk is kept
when a fetch fails):

    ExcelOutput/MonsterConfig.json            each variant: its template, HPModifyRatio, own EliteGroup, its skills
                                              and the params it overrides
    ExcelOutput/MonsterTemplateConfig.json    each template: HPBase, its JsonConfig
    ExcelOutput/MonsterSkillConfig.json       each skill's trigger key ("PassiveSkill04") and params
    ExcelOutput/HardLevelGroup.json           HP by a stage's HardLevelGroup and level
    ExcelOutput/EliteGroup.json               HP scale by elite group
    ExcelOutput/InfiniteEliteGroup.json       the same for the waves of Anomaly Arbitration (345+)
    ExcelOutput/StageInfiniteWaveConfig.json  each Pure Fiction / Anomaly Arbitration wave: its params ([1] is its
                                              HP bonus) and monster groups
    ExcelOutput/StageInfiniteMonsterGroup.json  each such group's monsters and elite group
    ExcelOutput/StageInvasionConfig.json      each stage's Voracity Corrosion: its level (InvasionID) and the
                                              corroded monsters

The params the corroded monsters are given (MDF_Param1..5) aren't in these files: the stage ability
ChallengePeakBattle_GluttonyAbility_LV<n> reads them off each monster as the server hands them over, so they are
Hakushin's invasion.monster_param (the same for every stage of a level).

An enemy's HP bars and the Voracity that is its own come from its JsonConfig and abilities:

    Config/ConfigCharacter/Monster/...      the JsonConfig: MaxMonsterPhase, PhaseList, AbilityList, DynamicValues
                                            (a config with a ParentConfigPath takes what it lacks from its parent)
    Config/ConfigAbility/Monster/<name>_Ability.json   the abilities ("Monster_W5_Gluttony_00_Passive01" is in
                                            Monster_W5_Gluttony_00_Ability.json)

Hakushin's monster files don't always carry these: the Divine Skull of Indulgence that is Anomaly Arbitration's King
in "Glee and Gloom" (503501202) has no MaxMonsterPhase or PhaseList there, though the game gives it three bars, the
last 2.35 times as big; Asat Pramad on Plight (801503006) has bars of 1 / 1.2 / 1.65 in the game, 1 / 1 / 1.9 there.

A bar's PhaseMaxHPRatio is a number, or a dynamic value: the JsonConfig's DynamicValues names its hash as a skill
param (TriggerKey, Index), the monster's skill with that trigger key gives ParamList[Index], unless the variant's
OverrideSkillParams sets it (-1 keeps the skill's own). The Divine Skull's third bar reads PassiveSkill04's 7th param:
2.222222, set to 2.35 for the King.

An ability that adds MCommon_Gluttony_Unique (or MCommon_Gluttony_LV<n>) to the monster hands it MDF_Param1..5, read
the same way. MCommon_Gluttony_Unique works as MCommon_Gluttony_LV4 does (the same params in the same places, with
the Elation DMG branch; GlobalModifier_Common_Gluttony.json), so its extra HP is worked out as for a Lv 4 corrosion
(see hsr_enemies.voracity_extra). The King's are PassiveSkill01's [0.77, 1.6, 1, 3, 1.6] with the 2nd and 5th set to
1: [0.77, 1, 1, 3, 1].

The game's files name some keys with scrambled words that change from version to version (the overridden skill's id
and its params, the corroded monster and its params), so those are found by their shape.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

log = logging.getLogger(__name__)

GAME_DATA = "https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/main"
TABLES = {"monsters": "ExcelOutput/MonsterConfig.json", "templates": "ExcelOutput/MonsterTemplateConfig.json",
          "skills": "ExcelOutput/MonsterSkillConfig.json", "hard": "ExcelOutput/HardLevelGroup.json",
          "elite": "ExcelOutput/EliteGroup.json", "infinite": "ExcelOutput/InfiniteEliteGroup.json",
          "waves": "ExcelOutput/StageInfiniteWaveConfig.json", "groups": "ExcelOutput/StageInfiniteMonsterGroup.json",
          "invasions": "ExcelOutput/StageInvasionConfig.json"}
REQUIRED = ("monsters", "templates", "skills", "hard", "elite")  # without these the files aren't used at all
MAX_AGE = 12 * 3600  # the tables on disk are fetched again when this old
GLUTTONY = re.compile(r"^MCommon_Gluttony_(Unique|LV(\d))$")
UNIQUE_LEVEL = 4  # MCommon_Gluttony_Unique works out as Lv 4 does (see above)


def _num(v) -> float | None:
    if isinstance(v, dict):
        v = v.get("Value")
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _rows(data) -> list[dict]:
    rows = data if isinstance(data, list) else list((data or {}).values()) if isinstance(data, dict) else []
    return [r for r in rows if isinstance(r, dict)]


def overrides(monster: dict, skill_ids: set[int]) -> dict[int, list[float]]:
    """The variant's OverrideSkillParams, skill id -> params (-1: the skill's own). Each entry's keys are scrambled: the
    skill is the whole number that is one of the monster's skills, the params the list of {"Value": x}."""
    out = {}
    for entry in monster.get("OverrideSkillParams") or ():
        if not isinstance(entry, dict):
            continue
        skill = next((int(v) for v in entry.values() if isinstance(v, int) and v in skill_ids), None)
        params = next((v for v in entry.values() if isinstance(v, list) and all(isinstance(p, dict) for p in v)), None)
        if skill is not None and params is not None:
            out[skill] = [_num(p) if _num(p) is not None else -1.0 for p in params]
    return out


class Monster:
    """One variant's skills (trigger key -> params, overrides applied) and JsonConfig (merged with its parents')."""

    def __init__(self, skills: dict[str, list[float]], config: dict):
        self.skills = skills
        self.config = config

    def value(self, expr) -> float | None:
        """A number in the config: written plainly ({"Value": x} or {"FixedValue": ...}) or a dynamic value that is
        one hash read from a skill param."""
        if not isinstance(expr, dict):
            return _num(expr)
        if not expr.get("IsDynamic"):
            return _num(expr.get("FixedValue", expr))
        hashes = ((expr.get("PostfixExpr") or {}).get("DynamicHashes") or [])
        if len(hashes) != 1:
            return None  # a sum or a product of several: not worked out
        floats = ((self.config.get("DynamicValues") or {}).get("Floats") or {})
        info = (floats.get(str(hashes[0])) or {}).get("ReadInfo") or {}
        if info.get("Type") != "SkillParam":
            return None
        params = self.skills.get(str(info.get("TriggerKey"))) or []
        index = int(info.get("Index", -1))
        return params[index] if 0 <= index < len(params) else None

    def phases(self) -> list[float]:
        """Each HP bar's size ([1.0] for one bar)."""
        count = int(_num(self.config.get("MaxMonsterPhase")) or 1)
        listed = [p for p in self.config.get("PhaseList") or () if isinstance(p, dict)]
        out = []
        for i in range(max(1, count)):
            entry = listed[i] if i < len(listed) else {}
            ratio = self.value(entry["PhaseMaxHPRatio"]) if "PhaseMaxHPRatio" in entry else 1.0
            out.append(ratio if ratio and ratio > 0 else 1.0)
        return out


def gluttony(abilities: list[dict], monster: Monster) -> dict:
    """The Voracity the monster's own abilities give it: {"voracity": MDF_Param1..5, "corrosion": level, "innate":
    True}, or {} when they give none (or its params can't all be read)."""
    for ability in abilities:
        for task in _tasks(ability):
            name = (task.get("ModifierName") or {}).get("Value") if isinstance(task.get("ModifierName"), dict) else None
            found = GLUTTONY.match(name or "")
            target = (task.get("TargetType") or {}).get("Alias") if isinstance(task.get("TargetType"), dict) else None
            if not found or not str(task.get("$type", "")).endswith("AddModifier") or target not in (None, "Caster"):
                continue  # on itself only, not on its summons
            values = task.get("DynamicValues") or {}
            params = [monster.value(values.get(f"MDF_Param{i}")) for i in range(1, 6)]
            if all(p is not None for p in params):
                return {"voracity": params, "corrosion": int(found[2]) if found[2] else UNIQUE_LEVEL, "innate": True}
    return {}


def _tasks(o):
    """Every dict under o (an ability's tasks, however deep)."""
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from _tasks(v)
    elif isinstance(o, list):
        for v in o:
            yield from _tasks(v)


def ability_file(name: str) -> str | None:
    """Where an ability is: 'Monster_W5_Gluttony_00_Passive01' -> Config/ConfigAbility/Monster/
    Monster_W5_Gluttony_00_Ability.json; None for the shared ones ('Monster_Common_...')."""
    found = re.match(r"^(Monster_(?!Common_).+?_\d{2})_", name or "")
    return f"Config/ConfigAbility/Monster/{found[1]}_Ability.json" if found else None


def _int(v) -> int:
    n = _num(v)
    return int(n) if n is not None else 0


class Excel:
    """The tables (see TABLES), cut down to what is read."""

    def __init__(self, raw: dict[str, Any]):
        keep = ("MonsterTemplateID", "EliteGroup", "HPModifyRatio", "SkillList", "OverrideSkillParams")
        self.monsters = {int(r["MonsterID"]): {k: r.get(k) for k in keep}
                         for r in _rows(raw.get("monsters")) if "MonsterID" in r}
        self.templates = {int(r["MonsterTemplateID"]): {"HPBase": _num(r.get("HPBase")), "JsonConfig": r.get("JsonConfig")}
                          for r in _rows(raw.get("templates")) if "MonsterTemplateID" in r}
        self.skills = {int(r["SkillID"]): {"SkillTriggerKey": r.get("SkillTriggerKey"), "ParamList": r.get("ParamList")}
                       for r in _rows(raw.get("skills")) if "SkillID" in r}
        self.hard = {(_int(r.get("HardLevelGroup")), _int(r.get("Level"))): _num(r.get("HPRatio"))
                     for r in _rows(raw.get("hard")) if "HardLevelGroup" in r}
        self.elite = {_int(r.get("EliteGroup")): _num(r.get("HPRatio")) for r in _rows(raw.get("elite")) if "EliteGroup" in r}
        self.infinite = {_int(r.get("EliteGroup")): _num(r.get("HPRatio"))
                         for r in _rows(raw.get("infinite")) if "EliteGroup" in r}
        groups = {_int(r.get("InfiniteMonsterGroupID")): r for r in _rows(raw.get("groups"))}
        self.waves: dict[int, dict] = {}
        for r in _rows(raw.get("waves")):
            listed = [groups[g] for g in map(_int, r.get("MonsterGroupIDList") or ()) if g in groups]
            self.waves[_int(r.get("InfiniteWaveID"))] = {
                "param_list": [_num(p) or 0.0 for p in r.get("ParamList") or ()],
                "elite_group": _int(listed[0].get("EliteGroup")) if listed else None,
                "monster_group_id_list": [_int(m) for g in listed for m in g.get("MonsterList") or ()]}
        self.invasions: dict[int, dict] = {}
        for r in _rows(raw.get("invasions")):
            # each corroded monster's entry: a whole number (the monster) and a list (its params), keys scrambled
            listed = [next((v for v in e.values() if isinstance(v, int)), 0) for e in r.get("MonsterInvasionList") or ()
                      if isinstance(e, dict)]
            self.invasions[_int(r.get("StageID"))] = {"level": _int(r.get("InvasionID")), "monsters": [m for m in listed if m]}

    def hp_base(self, monster_id: int) -> tuple[float, int] | None:
        """(HPBase x HPModifyRatio, its own elite group) for this variant; None when the files don't have it."""
        row = self.monsters.get(int(monster_id))
        template = self.templates.get(_int((row or {}).get("MonsterTemplateID")))
        if not row or not template or not template.get("HPBase"):
            return None
        ratio = _num(row.get("HPModifyRatio"))
        return template["HPBase"] * (ratio if ratio is not None else 1.0), _int(row.get("EliteGroup"))


class TableStore:
    """The tables, kept on disk (CACHE_DIR/hsr_gamedata) and in memory, fetched again when MAX_AGE old."""

    def __init__(self, cache_dir: str | Path):
        self.dir = Path(cache_dir) / "hsr_gamedata"
        self.excel: Excel | None = None
        self.loaded = 0.0  # when self.excel was built (time.time())
        self.lock = asyncio.Lock()

    async def get(self, fetch: Callable[[str], Awaitable[bytes | None]]) -> Excel | None:
        """The tables (fetch: a path under GAME_DATA -> its bytes, or None); None when they can't be had."""
        async with self.lock:
            if self.excel is not None and time.time() - self.loaded < MAX_AGE:
                return self.excel
            files = {name: self.dir / path.rsplit("/", 1)[-1] for name, path in TABLES.items()}

            def stale(f: Path) -> bool:
                try:
                    return time.time() - f.stat().st_mtime >= MAX_AGE
                except OSError:
                    return True

            async def refresh(name: str) -> None:
                try:
                    body = await fetch(TABLES[name])
                    if body:
                        json.loads(body)  # never keep a broken file
                        self.dir.mkdir(parents=True, exist_ok=True)
                        files[name].write_bytes(body)
                except Exception as exc:  # the copy on disk (if any) stays
                    log.info("Could not fetch %s: %s", TABLES[name], exc)

            await asyncio.gather(*(refresh(n) for n, f in files.items() if stale(f)))
            raw = {}
            for name, f in files.items():
                try:
                    raw[name] = json.loads(f.read_bytes())
                except (OSError, ValueError):
                    pass
            if not all(_rows(raw.get(n)) for n in REQUIRED):
                return self.excel  # an older copy in memory, else None (asked again later)
            self.excel, self.loaded = Excel(raw), time.time()
            return self.excel


class GameData:
    """An enemy's HP bars and own Voracity (see above), each config and ability file fetched once."""

    def __init__(self, excel: Excel | None, get: Callable[[str], Awaitable[Any]]):
        self.excel = excel
        self.get = get  # path under GAME_DATA -> its JSON, or None
        self.files: dict[str, asyncio.Future] = {}

    async def _file(self, path: str):
        if path not in self.files:  # one fetch for those asking at once
            self.files[path] = asyncio.ensure_future(self.get(path))
        return await self.files[path]

    async def _config(self, path: str, depth: int = 0) -> dict:
        """A JsonConfig, its parents' keys under its own (DynamicValues' floats merged)."""
        own = await self._file(path) if path else None
        if not isinstance(own, dict):
            return {}
        parent = await self._config(own.get("ParentConfigPath") or "", depth + 1) if depth < 4 else {}
        merged = parent | {k: v for k, v in own.items() if v not in (None, [], {})}
        floats = (((parent.get("DynamicValues") or {}).get("Floats") or {})
                  | ((own.get("DynamicValues") or {}).get("Floats") or {}))
        merged["DynamicValues"] = {**(merged.get("DynamicValues") or {}), "Floats": floats}
        return merged

    async def monster(self, monster_id: int) -> dict:
        """{"phases": [ratio per bar]} and its own Voracity (see gluttony) for this variant; {} when the game's files
        don't have it."""
        excel = self.excel
        row = excel.monsters.get(int(monster_id)) if excel else None
        template = excel.templates.get(_int((row or {}).get("MonsterTemplateID"))) if excel else None
        if not row or not template:
            return {}
        ids = [int(s) for s in row.get("SkillList") or () if isinstance(s, int)]
        changed = overrides(row, set(ids))
        by_key: dict[str, list[float]] = {}
        for sid in ids:
            skill = excel.skills.get(sid) or {}
            params = [_num(p) if _num(p) is not None else 0.0 for p in skill.get("ParamList") or ()]
            for i, v in enumerate(changed.get(sid) or ()):
                if v != -1 and i < len(params):
                    params[i] = v
            if key := skill.get("SkillTriggerKey"):
                by_key.setdefault(str(key), params)
        config = await self._config(str(template.get("JsonConfig") or ""))
        if not config:
            return {}
        mon = Monster(by_key, config)
        out: dict = {"phases": mon.phases()}
        names = [a for a in config.get("AbilityList") or () if isinstance(a, str)]
        files = list(dict.fromkeys(filter(None, map(ability_file, names))))
        abilities = []
        for data in await asyncio.gather(*(self._file(p) for p in files)):
            listed = (data or {}).get("AbilityList") if isinstance(data, dict) else None
            abilities += [a for a in listed or () if isinstance(a, dict) and a.get("Name") in names]
        return out | gluttony(abilities, mon)

    async def monsters(self, ids) -> dict[int, dict] | None:
        """monster() for each of these variants ({} for one the files don't have or that fails); None when the
        tables couldn't be had (to be asked again later)."""
        if self.excel is None or not self.excel.monsters:
            return None
        gate = asyncio.Semaphore(8)

        async def one(mid: int) -> dict:
            async with gate:
                try:
                    return await self.monster(mid)
                except Exception as exc:  # a file missing or shaped otherwise: Hakushin's alone
                    log.info("No game data for monster %s: %s", mid, exc)
                    return {}

        wanted = list(dict.fromkeys(int(i) for i in ids))
        return dict(zip(wanted, await asyncio.gather(*map(one, wanted))))
