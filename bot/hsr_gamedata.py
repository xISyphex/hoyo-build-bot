"""What Hakushin leaves out of a Star Rail boss, read from the game's own files (DimbreathBot/TurnBasedGameData), for
the HP and Voracity hsr_enemies shows.

Hakushin's monster files don't always carry a boss's HP bars: the Divine Skull of Indulgence that is Anomaly
Arbitration's King in "Glee and Gloom" (503501202) has no MaxMonsterPhase or PhaseList there, though the game gives it
three bars, the last 2.35 times as big. Nor do they show a Voracity that is the boss's own rather than the stage's
(the stage's is its "invasion", see hsr_enemies.voracity): that King's "Ravenous Primal Desire" puts
MCommon_Gluttony_Unique on itself, with no invasion on the stage. Both are read here, for the bosses only:

    ExcelOutput/MonsterConfig.json          the variant: its template, its skills and their overridden params
    ExcelOutput/MonsterTemplateConfig.json  the template's JsonConfig
    ExcelOutput/MonsterSkillConfig.json     each skill's trigger key ("PassiveSkill04") and params
    Config/ConfigCharacter/Monster/...      the JsonConfig: MaxMonsterPhase, PhaseList, AbilityList, DynamicValues
                                            (a config with a ParentConfigPath takes what it lacks from its parent)
    Config/ConfigAbility/Monster/<name>_Ability.json   the abilities ("Monster_W5_Gluttony_00_Passive01" is in
                                            Monster_W5_Gluttony_00_Ability.json)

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
and its params), so those are found by their shape.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, Awaitable, Callable

log = logging.getLogger(__name__)

GAME_DATA = "https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/main"
TABLES = ("ExcelOutput/MonsterConfig.json", "ExcelOutput/MonsterTemplateConfig.json", "ExcelOutput/MonsterSkillConfig.json")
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


class GameData:
    """The game's files, fetched as needed and kept: the three tables once, each config and ability file once."""

    def __init__(self, get: Callable[[str], Awaitable[Any]]):
        self.get = get  # path under GAME_DATA -> its JSON, or None
        self.tables: tuple[dict, dict, dict] | None = None
        self.files: dict[str, Any] = {}

    async def _file(self, path: str):
        if path not in self.files:
            self.files[path] = await self.get(path)
        return self.files[path]

    async def _tables(self) -> tuple[dict, dict, dict]:
        if self.tables is None:
            monsters, templates, skills = await asyncio.gather(*(self.get(p) for p in TABLES))
            self.tables = ({int(r["MonsterID"]): r for r in _rows(monsters) if "MonsterID" in r},
                           {int(r["MonsterTemplateID"]): r for r in _rows(templates) if "MonsterTemplateID" in r},
                           {int(r["SkillID"]): r for r in _rows(skills) if "SkillID" in r})
        return self.tables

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
        monsters, templates, skills = await self._tables()
        row = monsters.get(int(monster_id))
        template = templates.get(int((row or {}).get("MonsterTemplateID") or 0))
        if not row or not template:
            return {}
        ids = [int(s) for s in row.get("SkillList") or () if isinstance(s, int)]
        changed = overrides(row, set(ids))
        by_key: dict[str, list[float]] = {}
        for sid in ids:
            skill = skills.get(sid) or {}
            params = [_num(p) if _num(p) is not None else 0.0 for p in skill.get("ParamList") or ()]
            for i, v in enumerate(changed.get(sid) or ()):
                if v != -1 and i < len(params):
                    params[i] = v
            if key := skill.get("SkillTriggerKey"):
                by_key.setdefault(str(key), params)
        config_path = str(template.get("JsonConfig") or "")
        config = await self._config(config_path)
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
        try:
            monsters, templates, _ = await self._tables()
        except Exception as exc:
            log.info("No game data tables: %s", exc)
            monsters = templates = {}
        if not monsters or not templates:
            self.tables = None
            return None
        out = {}
        for mid in dict.fromkeys(int(i) for i in ids):
            out[mid] = {}
            try:
                if found := await self.monster(mid):
                    out[mid] = found
            except Exception as exc:  # a file missing or shaped otherwise: Hakushin's alone
                log.info("No game data for monster %s: %s", mid, exc)
        return out
