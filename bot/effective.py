"""Which substats each character wants ("effective" substats), for the count on the build card.

Star Rail and Zenless Zone Zero ship these in the game data itself (the in-game relic recommendations and Fairy's
disc recommendations, the same lists HoYoLAB shows), read from Hakushin's copy of the game data. Genshin only has
them on HoYoLAB, so they are picked up from HoYoLAB's character details whenever the bot reads them.

Saved as {game: {character id: [stat names as the cards show them]}} in CACHE_DIR/effective_stats.json.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path

from .games import genshin as gi
from .games import starrail as sr
from .games import zenless as zz
from .models import CharacterBuild, Gear

log = logging.getLogger(__name__)

HAKUSHIN = "https://static.nanoka.cc"
MAX_AGE = 24 * 3600
# HoYoLAB's Genshin property types are the game's own fight property numbers.
GI_PROPS = {
    2: "FIGHT_PROP_HP", 3: "FIGHT_PROP_HP_PERCENT", 5: "FIGHT_PROP_ATTACK", 6: "FIGHT_PROP_ATTACK_PERCENT",
    8: "FIGHT_PROP_DEFENSE", 9: "FIGHT_PROP_DEFENSE_PERCENT", 20: "FIGHT_PROP_CRITICAL",
    22: "FIGHT_PROP_CRITICAL_HURT", 23: "FIGHT_PROP_CHARGE_EFFICIENCY", 28: "FIGHT_PROP_ELEMENT_MASTERY",
}


# Substats counted as effective on top of the game's own recommendation, per game and character id (Syphex). Added
# when the table is read, so they survive every refresh from Hakushin.
EXTRA = {
    "zzz": {
        "1091": ["AP"],   # Miyabi: Anomaly Proficiency
        "1601": ["PEN"],  # Sunbringer: flat PEN
    },
}


def _key(character_id) -> str:
    return str(character_id).split("-")[0]  # Genshin's Traveler ids carry their element ("10000007-704")


def hsr_names(props: list[str]) -> list[str]:
    return [sr.PROP_SHORT.get(p, p) for p in props]


def zzz_names(prop_ids: list[int]) -> list[str]:
    return [zz._prop_stat(int(p), 0).name for p in prop_ids]


def genshin_names(prop_types: list[int]) -> list[str]:
    return [gi._prop(GI_PROPS[int(t)], 0).name for t in prop_types if int(t) in GI_PROPS]


def genshin_recommended(item: dict) -> list[int] | None:
    """The recommended substat types in one character of HoYoLAB's raw Genshin character details, if it has them.

    HoYoLAB lists them as recommend_relic_property → recommend_properties → sub_property_list (the player's own
    custom picks sit next to them; only HoYoLAB's recommendation is used)."""
    rec = item.get("recommend_relic_property")
    if not isinstance(rec, dict):
        return None
    subs = (rec.get("recommend_properties") or {}).get("sub_property_list")
    return [int(t) for t in subs] if subs else None


class EffectiveStats:
    def __init__(self, cache_dir: str | Path):
        self.path = Path(cache_dir) / "effective_stats.json"
        self.table: dict[str, dict[str, list[str]]] = {"genshin": {}, "hsr": {}, "zzz": {}}
        # Star Rail: the sets the game recommends per character, best first ({"relic": [ids], "planar": [ids]}).
        self.sets: dict[str, dict[str, list[int]]] = {}
        # ZZZ effect texts for the combat buffs on the build card (bot/zzz_buffs.py): {"sets": {suit id: {"2", "4"}},
        # "weapons": {id: {refinement: text}}, "agents": {id: {"passive": {level: [texts]}, "mindscapes": {n: text}}}}
        self.zzz_texts: dict[str, dict] = {}
        self.updated = 0.0
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            for game in self.table:
                self.table[game].update(data.get(game, {}))
            self.sets.update(data.get("hsr_sets", {}))
            self.zzz_texts.update(data.get("zzz_texts", {}))
            self.updated = float(data.get("updated", 0))
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            log.exception("Could not read %s", self.path)

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps({**self.table, "hsr_sets": self.sets, "zzz_texts": self.zzz_texts, "updated": self.updated}, indent=1, sort_keys=True), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            log.exception("Could not save %s", self.path)

    async def _refresh_zzz_texts(self, get, version: str | None, agents: dict) -> None:
        """Disc set effects and W-Engine passives (per refinement), for the build card's combat buffs."""
        if not version:
            return
        sets = await get(f"zzz/{version}/equipment.json")
        weapons = await get(f"zzz/{version}/weapon.json")
        texts: dict[str, dict] = {"sets": {}, "weapons": {}, "agents": agents or self.zzz_texts.get("agents", {})}
        for suit, entry in (sets or {}).items():
            en = entry.get("en") if isinstance(entry, dict) else None
            if isinstance(en, dict):
                texts["sets"][str(suit)] = {"2": en.get("desc2", ""), "4": en.get("desc4", "")}
        ids = list(weapons or {})
        details = await asyncio.gather(*(get(f"zzz/{version}/en/weapon/{wid}.json") for wid in ids))
        for wid, detail in zip(ids, details):
            talents = detail.get("talents") if isinstance(detail, dict) else None
            if isinstance(talents, dict):
                texts["weapons"][str(wid)] = {str(r): t.get("desc", "") for r, t in talents.items() if isinstance(t, dict)}
        for part in ("sets", "weapons"):
            if not texts[part]:  # Hakushin didn't answer: keep what we had
                texts[part] = self.zzz_texts.get(part, {})
        self.zzz_texts = texts

    def is_stale(self) -> bool:
        return time.time() - self.updated > MAX_AGE or not self.sets or not self.zzz_texts.get("weapons")

    def wanted(self, build: CharacterBuild) -> set[str] | None:
        """The substats this character wants, or None if nobody has said yet."""
        key = _key(build.character_id)
        names = self.table.get(build.game, {}).get(key)
        return set(names) | set(EXTRA.get(build.game, {}).get(key, ())) if names else None

    def recommended_sets(self, character_id, planar: bool) -> list[int]:
        """The ids of the relic (or planar) sets Star Rail itself recommends for a character, best first."""
        return list(self.sets.get(_key(character_id), {}).get("planar" if planar else "relic", []))

    def learn(self, game: str, character_id, names: list[str]) -> None:
        if names and self.table[game].get(_key(character_id)) != names:
            self.table[game][_key(character_id)] = names
            self._save()

    def learn_genshin(self, raw: dict) -> None:
        """Picks up recommendations from HoYoLAB's raw Genshin character details."""
        for item in raw.get("list", []):
            types = genshin_recommended(item)
            if types:
                self.learn("genshin", (item.get("base") or item).get("id"), genshin_names(types))

    async def refresh(self, session) -> None:
        """Reads Star Rail's and ZZZ's recommendations from the live game data."""
        try:
            async with session.get(f"{HAKUSHIN}/manifest.json") as resp:
                resp.raise_for_status()
                manifest = await resp.json(content_type=None)
        except Exception:
            log.exception("Could not read Hakushin's manifest; keeping the saved effective stats")
            return
        sem = asyncio.Semaphore(8)
        agents: dict[str, dict] = {}

        async def get(path: str):
            async with sem:
                try:
                    async with session.get(f"{HAKUSHIN}/{path}") as resp:
                        if resp.status != 200:
                            return None
                        return await resp.json(content_type=None)
                except Exception:
                    return None

        for game, pick, names in (
            ("hsr", lambda d: (d.get("relics") or {}).get("sub_affix_property_list"), hsr_names),
            ("zzz", lambda d: (d.get("fairy_recommend") or {}).get("part_sub_list"), zzz_names),
        ):
            version = (manifest.get(game) or {}).get("live")
            index = await get(f"{game}/{version}/character.json") if version else None
            if not index:
                log.warning("No %s character list on Hakushin", game)
                continue
            ids = list(index)
            details = await asyncio.gather(*(get(f"{game}/{version}/en/character/{cid}.json") for cid in ids))
            for cid, detail in zip(ids, details):
                props = pick(detail) if isinstance(detail, dict) else None
                if props:
                    self.table[game][_key(cid)] = names(props)
                if game == "zzz" and isinstance(detail, dict):
                    agents[_key(cid)] = zzz_agent_texts(detail)
                relics = detail.get("relics") if game == "hsr" and isinstance(detail, dict) else None
                if relics and (relics.get("set4_id_list") or relics.get("set2_id_list")):
                    self.sets[_key(cid)] = {"relic": [int(i) for i in relics.get("set4_id_list") or []],
                                            "planar": [int(i) for i in relics.get("set2_id_list") or []]}
        await self._refresh_zzz_texts(get, (manifest.get("zzz") or {}).get("live"), agents)
        self.updated = time.time()
        self._save()
        log.info("Effective stats: %s", {g: len(t) for g, t in self.table.items()})


def zzz_agent_texts(detail: dict) -> dict:
    """An agent's core passive (per core level, 1 = none) and Mindscape texts, from Hakushin's character details."""
    levels = ((detail.get("passive") or {}).get("level") or {}).values()
    passive = {str(v.get("level")): [d for d in v.get("desc") or [] if d] for v in levels if isinstance(v, dict)}
    mindscapes = {str(k): t.get("desc", "") for k, t in (detail.get("talent") or {}).items() if isinstance(t, dict)}
    return {"passive": passive, "mindscapes": mindscapes}


def piece_count(piece: Gear, wanted: set[str]) -> int:
    """Rolls that went into the substats the character wants, the first (base) roll included."""
    return sum(max(s.rolls, 1) for s in piece.subs if s.name in wanted)
