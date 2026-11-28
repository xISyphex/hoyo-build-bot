"""Runs an optimize request from the page on the damage engine (bot/calc).

The page's settings (bot/web/schema.py) become a calc EvaluateRequest: the character's level, ascension, eidolon,
ability levels, traces, light cone and superimposition, up to three teammates with their eidolons, light cones and
sets, the set filters, Speed, the excluded characters and the conditional-effect toggles. The relics are the
session's, converted by bot/web/convert.py.

With no light cone chosen ("auto"), the best of the character's Path worn on the account is used: the search runs with
the likeliest one, the six relics it finds are scored with every candidate, and the search runs again when another
cone wins.

A search reports its progress and can be cancelled (Run.cancel(), from POST /api/hsr/optimize/cancel).
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field

from .. import calc, optimize
from ..calc.api import toggle_specs
from ..calc.engine import CalcError
from ..calc.gamedata import STAT_ANCHORS, TRACE_ANCHORS, GameData
from ..calc.model import DEFAULT_LEVELS, STAT_NAMES
from .convert import session_relics
from .inventory import info_of, inventory
from .sessions import Session

ABILITY_KINDS = {"Basic ATK": "basic", "Skill": "skill", "Ultimate": "ult", "Talent": "talent",
                 "Memosprite Skill": "memo_skill", "Memosprite Talent": "memo_talent"}
MAX_AUTO_CONES = 12
SHOWN_STATS = ("hp", "atk", "def", "spd", "cr", "cd", "be", "ehr", "res", "err", "ohb", "elation")
FLAT_STATS = {"hp", "atk", "def", "spd"}


class EngineError(Exception):
    """A request that is valid but can't be run (no relic for a slot, unknown game data...). Safe to show."""


class Cancelled(Exception):
    """The player cancelled the search."""


@dataclass
class Run:
    """One search in progress: how far it got (0..1), what it is doing, and whether it was asked to stop."""

    started: float = field(default_factory=time.time)
    fraction: float = 0.0
    phase: str = "Preparing"
    cancelled: bool = False

    def cancel(self) -> None:
        self.cancelled = True

    def reporter(self, start: float, span: float, phase: str):
        def report(fraction: float) -> None:
            if self.cancelled:
                raise Cancelled()
            self.phase = phase
            self.fraction = max(self.fraction, min(1.0, start + span * float(fraction)))
        return report

    def to_dict(self) -> dict:
        return {"running": True, "fraction": round(self.fraction, 4), "phase": self.phase,
                "elapsed_s": round(time.time() - self.started, 1), "cancelled": self.cancelled}


# ---------------------------------------------------------------------------------------------------------------
# The page's settings -> calc request


def owned_build(session: Session, cid: str):
    return next((b for b in session.builds if b.character_id == cid), None)


def ability_levels(meta_char: dict | None, given: dict[str, int]) -> dict[str, int]:
    """Ability point id -> level (the page's) as calc's basic/skill/ult/talent/memo levels, capped before eidolons."""
    kinds = {a["id"]: ABILITY_KINDS.get(a["type"]) for a in (meta_char or {}).get("abilities", [])}
    out: dict[str, int] = {}
    for pid, level in given.items():
        kind = kinds.get(pid)
        if kind and kind not in out and level is not None:
            out[kind] = max(1, min(int(level), DEFAULT_LEVELS[kind]))
    return out


def trace_flags(assets, meta_char: dict | None, unlocked: list[str]) -> dict[str, bool] | None:
    """The page's unlocked trace ids as calc's ability_1..3 / stat_1..10 flags (None: the page knows no traces, so
    all count as unlocked)."""
    traces = (meta_char or {}).get("traces") or []
    if not traces:
        return None
    tree = assets.data.get("srr_skill_trees", {})
    on = set(unlocked)
    flags: dict[str, bool] = {}
    for t in traces:
        anchor = (tree.get(t["id"]) or {}).get("anchor")
        if anchor in TRACE_ANCHORS:
            flags[f"ability_{TRACE_ANCHORS[anchor]}"] = t["id"] in on
        elif anchor in STAT_ANCHORS:
            flags[f"stat_{STAT_ANCHORS[anchor]}"] = t["id"] in on
    return flags or None


def cone_request(cone: dict | None) -> calc.ConeRequest | None:
    if not cone:
        return None
    return calc.ConeRequest(id=str(cone["id"]), rank=int(cone.get("rank", 1)), level=int(cone.get("level", 80)))


def set_filters(options: dict) -> tuple[list[str], list[str]]:
    relic = [options["relic_set"]] if options.get("relic_set") else []
    return relic, [options["planar_set"]] if options.get("planar_set") else []


def build_request(ctx, session: Session, config: dict, cone: dict | None = None, toggles: dict | None = None
                  ) -> calc.EvaluateRequest:
    """The calc request for the page's settings. cone: the light cone to use when the page left it on auto."""
    main = config["character"]
    options = config["options"]
    cid = main["id"]
    meta_char = ctx.meta.character(cid)
    mine = owned_build(session, cid)
    eidolon = main["eidolon"] if main.get("eidolon") is not None else (mine.constellation if mine else 0)
    chosen = main.get("light_cone")
    lc = cone_request(cone if chosen == "auto" else chosen if isinstance(chosen, dict) else None)
    character = calc.CharacterRequest(
        id=cid, level=main["level"], ascension=main["ascension"], eidolon=int(eidolon),
        abilities=ability_levels(meta_char, main.get("abilities") or {}),
        traces=trace_flags(ctx.assets, meta_char, main.get("traces") or []) if "traces" in main.get("given", ["traces"]) else None,
        light_cone=lc)
    teammates = [calc.TeammateRequest(id=t["id"], eidolon=t["eidolon"], light_cone=cone_request(t.get("light_cone")),
                                      relic_set=t.get("relic_set"), planar_set=t.get("planar_set"))
                 for t in config["teammates"]]
    relic_sets, planar_sets = set_filters(options)
    req = calc.EvaluateRequest(character=character, teammates=teammates, relic_sets=relic_sets, planar_sets=planar_sets,
                               speed=options.get("speed") is not False, excluded_owners=list(options["exclude"]),
                               enemy=calc.EnemyOptions(count=int(options.get("enemies", 1))))
    req.toggles = usable_toggles(ctx.assets, req, config.get("toggles") if toggles is None else toggles,
                                 extra_sets(ctx, session) if not relic_sets else ())
    return req


def extra_sets(ctx, session: Session) -> list[str]:
    """The relic sets of the session's relics (the sets an "any set" search may put on the character)."""
    return sorted({r.set_id for r in calc_relics(ctx, session) if int(r.set_id) < 300}, key=int)


def usable_toggles(assets, req: calc.EvaluateRequest, given: dict | None, sets=()) -> dict:
    """The page's toggle values that exist for this request, clamped to their range (a toggle of a teammate who left
    the team, or of a set no longer picked, is dropped)."""
    if not given:
        return {}
    specs = {t["key"]: t for t in toggle_specs(assets, req, sets)}
    out = {}
    for key, value in given.items():
        spec = specs.get(key)
        if spec is None:
            continue
        value = 1.0 if value is True else 0.0 if value is False else float(value)
        out[key] = min(spec["max"], max(spec["min"], value))
    return out


def toggles_for(ctx, session: Session, config: dict) -> dict:
    """The toggles the page should show for its settings, grouped by source, with the values it sent."""
    cones = auto_cones(ctx, session, config) if auto(config) else []
    req = build_request(ctx, session, config, cone=cones[0] if cones else None)
    sets = extra_sets(ctx, session) if not req.relic_sets else ()
    specs = toggle_specs(ctx.assets, req, sets)
    gd = GameData(ctx.assets)
    groups: dict[str, dict] = {}
    names = {"main": gd.name(req.character.id), **{f"tm{i}": gd.name(t.id) for i, t in enumerate(req.teammates)}}
    for spec in specs:
        owner, part = spec["owner"], spec["part"]
        group = "character" if owner == "main" and part == "char" else "light_cone" if owner == "main" and part == "lc" \
            else "sets" if owner == "main" else "teammates"
        key = f"{owner}.{part}" + (f".{spec['key'].split('.')[2]}" if part == "set" else "")
        entry = groups.setdefault(key, {"key": key, "group": group, "owner": owner, "owner_name": names.get(owner, owner),
                                        "part": part, "source": spec["source"], "toggles": []})
        entry["toggles"].append({k: spec[k] for k in ("key", "id", "kind", "value", "default", "min", "max", "text", "options")}
                                | {"step": _step(spec)})
    order = {"character": 0, "light_cone": 1, "sets": 2, "teammates": 3}
    return {"groups": sorted(groups.values(), key=lambda g: (order[g["group"]], g["owner"], g["part"] != "char", g["key"])),
            "auto_light_cone": _cone_face(ctx, req.character.light_cone, True) if auto(config) and req.character.light_cone else None}


def _step(spec: dict) -> float:
    values = (spec["min"], spec["max"], spec["default"])
    return 1.0 if all(float(v).is_integer() for v in values) and spec["max"] - spec["min"] >= 1 else 0.01


def auto(config: dict) -> bool:
    return config["character"].get("light_cone") == "auto"


def auto_cones(ctx, session: Session, config: dict) -> list[dict]:
    """Light cones of the character's Path worn on the account, likeliest first: the character's own, then by rarity
    and superimposition."""
    cid = config["character"]["id"]
    gd = GameData(ctx.assets)
    try:
        path = gd.path(cid)
    except Exception:  # a beta character the engine data doesn't know
        return []
    best: dict[str, dict] = {}
    for b in session.builds:
        eq = info_of(b).get("equipment")
        if not eq or not gd.cone_exists(str(eq.get("tid"))):
            continue
        lid = str(eq["tid"])
        if gd.cone_path(lid) != path:
            continue
        cone = {"id": lid, "level": int(eq.get("level", 80) or 80), "rank": int(eq.get("rank", 1) or 1),
                "owner": b.character_id, "owner_name": b.name}
        old = best.get(lid)
        if old is None or (cone["owner"] == cid) or (old["owner"] != cid and (cone["rank"], cone["level"]) > (old["rank"], old["level"])):
            best[lid] = cone
    rarity = lambda lid: int(ctx.assets.data.get("hsr_weapons", {}).get(lid, {}).get("Rarity") or 0)
    return sorted(best.values(), key=lambda c: (c["owner"] != cid, -rarity(c["id"]), -c["rank"], -c["level"]))[:MAX_AUTO_CONES]


# ---------------------------------------------------------------------------------------------------------------
# Running


def live_relics(ctx, session: Session) -> list[calc.Relic]:
    """The relics the session's characters wear (HoYoLAB / Enka), in the engine's format."""
    if "live_relics" not in session.cache:
        _, ids = inventory(ctx.assets, session)
        session.cache["live_relics"] = session_relics(ctx.assets, session.builds, ids,
                                                      optimize._id_of(optimize.set_ids(ctx.assets)))
    return session.cache["live_relics"]


def calc_relics(ctx, session: Session) -> list[calc.Relic]:
    """Every relic the search may use: the worn ones, then the imported ones (already de-duplicated)."""
    if "calc_relics" not in session.cache:
        session.cache["calc_relics"] = live_relics(ctx, session) + list(session.imported)
    return session.cache["calc_relics"]


def _search(ctx, session, config, run: Run, cone, start, span, phase):
    req = build_request(ctx, session, config, cone=cone)
    result = calc.optimize(ctx.assets, req, calc_relics(ctx, session), run.reporter(start, span, phase))
    return req, result


def search_blocking(ctx, session: Session, config: dict, run: Run):
    """(request, OptimizeResult, the auto light cone used or None, cones tried). Runs in a worker thread."""
    if not auto(config):
        req, result = _search(ctx, session, config, run, None, 0.0, 1.0, "Searching")
        return req, result, None, 0
    cones = auto_cones(ctx, session, config)
    if not cones:
        req, result = _search(ctx, session, config, run, None, 0.0, 1.0, "Searching")
        return req, result, None, 0
    first = cones[0]
    req, result = _search(ctx, session, config, run, first, 0.0, 0.6 if len(cones) > 1 else 1.0,
                          f"Searching with {GameData(ctx.assets).cone_name(first['id'])}")
    if len(cones) == 1 or result.best is None:
        return req, result, first, 1
    by_uid = {r.uid: r for r in calc_relics(ctx, session)}
    picked = [by_uid[u] for u in result.best.relics]
    report = run.reporter(0.6, 0.1, "Comparing light cones")
    scores = []
    for i, cone in enumerate(cones):
        report(i / len(cones))
        ev = calc.evaluate(ctx.assets, build_request(ctx, session, config, cone=cone), picked)
        scores.append(ev.total)
    best = max(range(len(cones)), key=lambda i: scores[i])
    if best == 0:
        return req, result, first, len(cones)
    cone = cones[best]
    req2, result2 = _search(ctx, session, config, run, cone, 0.7, 0.3,
                            f"Searching with {GameData(ctx.assets).cone_name(cone['id'])}")
    if result2.best is not None and result2.best.total >= result.best.total:
        return req2, result2, cone, len(cones)
    return req, result, first, len(cones)


def _cone_face(ctx, lc: calc.ConeRequest | None, is_auto: bool, owner_name: str | None = None) -> dict | None:
    if lc is None:
        return None
    gd = GameData(ctx.assets)
    return {"id": lc.id, "name": gd.cone_name(lc.id), "level": lc.level, "rank": lc.rank, "auto": is_auto,
            "owner_name": owner_name}


def _stat_line(key: str, value: float) -> dict:
    text = f"{value:,.1f}" if key == "spd" else f"{value:,.0f}" if key in FLAT_STATS else f"{value * 100:.1f}%"
    return {"key": key, "name": STAT_NAMES.get(key, key), "value": text, "raw": value}


def _approximate_reasons(evaluation) -> list[str]:
    out = [n for n in evaluation.notes if "approximate" in n]
    if not out:
        out.append(f"{evaluation.character['name']} has no definition yet: the kit is read from the game's ability "
                   "text.")
    return list(dict.fromkeys(out))


async def run(ctx, session: Session, config: dict, character_name: str, job: Run | None = None) -> dict:
    job = job or Run()
    cid = config["character"]["id"]
    options = config["options"]
    owned = {b.character_id: b.name for b in session.builds}
    if any(c not in owned for c in options["exclude"]):
        raise EngineError("Only the account's own characters can be excluded.")
    usable = {r.set_id for r in calc_relics(ctx, session) if r.location not in options["exclude"]}
    for key in ("relic_set", "planar_set"):
        sid = options.get(key)
        if sid and sid not in usable:
            raise EngineError(f"None of the account's usable relics are {GameData(ctx.assets).set_name(sid)}.")
    try:
        req, result, cone, tried = await asyncio.to_thread(search_blocking, ctx, session, config, job)
    except CalcError as exc:
        raise EngineError(str(exc)) from None
    # Cancelled passes through to the caller
    job.fraction, job.phase = 1.0, "Done"
    if result.best is None:
        raise EngineError(" ".join(result.notes) or "No combination of relics fits these settings.")
    best = result.best
    entries, _ = inventory(ctx.assets, session)
    by_id = {r["id"]: r for r in entries}
    relics = [by_id[u] for u in best.relics if u in by_id]
    gd = GameData(ctx.assets)
    mine = owned_build(session, cid)
    current = result.current.total if result.current is not None else None
    sets = [{"id": sid, "name": gd.set_name(sid), "pieces": n} for sid, n in
            sorted(best.sets.items(), key=lambda kv: (int(kv[0]) >= 300, -kv[1]))]
    return {
        "character": {"id": cid, "name": best.character["name"] or character_name,
                      "source": mine.source if mine else "unowned", "eidolon": req.character.eidolon,
                      "level": req.character.level, "reviewed": bool(best.character.get("reviewed"))},
        "total": best.total,
        "unit": best.unit,
        "current_total": current,
        "gain": (best.total / current - 1) * 100 if current else None,
        "approximate": bool(best.approximate),
        "approximate_reasons": _approximate_reasons(best) if best.approximate else [],
        "relics": relics,
        "sets": sets,
        "light_cone": _cone_face(ctx, req.character.light_cone, cone is not None, cone and cone["owner_name"]),
        "light_cones_tried": tried,
        "team": [{"id": t.id, "name": gd.name(t.id), "eidolon": t.eidolon} for t in req.teammates],
        "stats": [_stat_line(k, best.stats[k]) for k in SHOWN_STATS if k in best.stats
                  and (k in ("hp", "atk", "def", "spd", "cr", "cd") or abs(best.stats[k]) > 1e-9)]
                 + [_stat_line(k, best.stats[k]) for k in best.stats if k.startswith("dmg_") and best.stats[k] > 1e-9],
        "abilities": [{"key": a["key"], "name": a["name"], "per_use": a["per_use"], "uses": a["uses"], "total": a["total"]}
                      for a in best.abilities],
        "toggles": dict(req.toggles),
        "alternatives": len(result.alternatives),
        "combinations": result.combinations,
        "candidates": result.candidates,
        "elapsed_ms": result.elapsed_ms,
        "excluded": sorted(options["exclude"]),
        "enemies": req.enemy.count,
        "notes": best.notes,
    }
