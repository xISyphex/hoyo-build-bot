"""Battle records: a player's endgame runs from HoYoLAB's Battle Chronicle, for /hsr-moc, /hsr-pf, /hsr-apoc,
/hsr-aa, /zzz-sd, /zzz-da and /genshin-records.

Each mode is read with genshin.py and boiled down to a Record: a few headline numbers and the teams that were used,
each character with their copies (eidolons / constellations / mindscapes) and their weapon's copies. HoYoLAB's
records only carry the character's own copies, so the weapon's come from the player's character list (the same one
the build cards use), when HoYoLAB shares it.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

import genshin

from .hsr_enemies import floor_number  # 'Crossing the Afterlife (XII)' -> 12, '04' -> 4
from .zzz_enemies import name_key  # 'Notorious - Dead End Butcher' -> 'notoriousdeadendbutcher'
from .models import CharacterBuild

log = logging.getLogger(__name__)


@dataclass
class Member:
    id: str
    icon_url: str | None
    level: int = 0
    rarity: int = 0  # 4 / 5 (ZZZ: A = 4, S = 5)
    copies: int | None = None  # eidolon / constellation / mindscape
    weapon_copies: int | None = None  # superimposition / refinement / phase
    weapon_rarity: int | None = None  # 3 / 4 / 5 (ZZZ: B = 3, A = 4, S = 5)


@dataclass
class Enemy:
    """A Star Rail node's enemy, or a ZZZ battle's boss: its full figure, name, level and HP (level and HP 0 when
    unknown)."""
    name: str
    art: str | None = None
    level: int = 0
    hp: int = 0  # per HP bar
    bars: int = 1  # how many HP bars it has (the site's "HP 6,241,196 x 2")
    phases: list[float] = field(default_factory=list)  # each bar's size, when they differ (the site's "P1 ... / P2 ...")
    change: float | None = None  # % more HP than when it last came in this mode (None: never before, or not known)
    prev_season: str = ""  # that season's name
    voracity: list[float] = field(default_factory=list)  # Voracity Corrosion's monster_param (see hsr_enemies)
    corrosion: int = 0  # the corrosion level
    rank: str = ""  # Star Rail's wave rows: "boss", "elite" or "" for an add
    icon: str | None = None  # and its portrait there
    count: int = 1  # how many stand at the wave's start (0: it only comes in later)
    summon: bool = False  # summoned by the boss (only known for corroded ones, see hsr_enemies.stage_waves)
    innate: bool = False  # its Voracity is its own, not the stage's (see hsr_gamedata): shown with no level
    prev_version: str = ""  # Star Rail: the version of the season it last came in ("4.4"), when known
    weak: list[str] = field(default_factory=list)  # ZZZ: the elements it's weak to ("Fire", ...; see zzz_enemies.elements)
    resist: list[str] = field(default_factory=list)  # and those it resists


@dataclass
class Wave:
    """One wave of a Star Rail node, every kind of enemy in it once (see hsr_enemies.stage_waves); or a ZZZ Shiyu
    Defense battle's every kind of enemy, over all its waves (see zzz_enemies.room_waves)."""
    enemies: list[Enemy] = field(default_factory=list)
    endless: bool = False  # Pure Fiction: more keep coming in
    waves: int = 0  # ZZZ: how many waves these enemies come in (the data doesn't say which comes in which)


@dataclass
class Team:
    label: str  # e.g. "Node 1", "Wolf Knight", "12-3 · First half"
    # This node's own results, each drawn with its icon: ("stars", "3/3"), ("cycles", "2"), ("score", "40,000"),
    # ("rating", "S"), ("time", "1:44"), ("text", "boss not defeated")
    chips: list[tuple[str, str]] = field(default_factory=list)
    members: list[Member] = field(default_factory=list)
    stage: str = ""  # set for a stage shown in its own row under the others, with this header (e.g. "King")
    art: str | None = None  # the boss's picture from HoYoLAB, faded into the panel
    left: list[tuple[str, str]] = field(default_factory=list)  # headline-style tiles beside a stage's box
    right: list[tuple[str, str]] = field(default_factory=list)
    plight: bool = False  # the King beaten on Plight (hard) mode: a red shimmer around the box
    bangboo: Member | None = None  # ZZZ: the Bangboo that came along
    # To look its enemies up by (see set_enemies). Star Rail: the node ("3" Starward); ZZZ Shiyu Defense: the battle's
    # layer id; Deadly Assault: the boss's name, then its place
    key: str = ""
    enemies: list[Enemy] = field(default_factory=list)  # the node's enemies (ZZZ: the boss), shown over its team
    waves: list[Wave] = field(default_factory=list)  # every wave with all its enemies (ZZZ: all its enemies), under them
    # False for a node / battle of the current season the player hasn't played: drawn with its enemies from the game
    # data and a "NOT ATTEMPTED YET" plate where the team and its results would be (see untried and settle)
    attempted: bool = True
    order: int = 0  # ZZZ: the battle's place in the game data (Shiyu Defense's battle 1 to 3, Deadly Assault's boss 1 to 3)


@dataclass
class Record:
    mode: str  # the trigger, e.g. "moc"
    title: str  # e.g. "Memory of Chaos"
    season: str = ""  # e.g. "Floor 12 · Lupine Moon"
    headline: list[tuple[str, str]] = field(default_factory=list)  # e.g. [("Stars", "36 / 36"), ("Cycles", "8")]
    teams: list[Team] = field(default_factory=list)
    empty: str | None = None  # why there's nothing to show, e.g. "No runs this season yet."
    medal: str | None = None  # Anomaly Arbitration's medal picture from HoYoLAB
    season_id: str = ""  # ZZZ: HoYoLAB's zone id for the season; Star Rail: the season's schedule id
    starts: str = ""  # ZZZ Deadly Assault: the day the season started ("2026-11-20"), to find it by when its id differs
    floor_id: str = ""  # Star Rail Memory of Chaos / Pure Fiction / Apocalyptic Shadow: the shown floor's maze id
    floor_no: int = 0  # and its number (Memory of Chaos XII -> 12, Apocalyptic Shadow difficulty 04 -> 4)
    # Star Rail Memory of Chaos: every floor played this season, shallowest first, as (floor, stars, cycles, quick clear)
    floors: list[tuple[str, int, int, bool]] = field(default_factory=list)


@dataclass(frozen=True)
class Mode:
    key: str
    title: str
    aliases: tuple[str, ...] = ()


MODES: dict[str, tuple[Mode, ...]] = {
    "hsr": (
        Mode("moc", "Memory of Chaos", ("memory", "chaos")),
        Mode("pf", "Pure Fiction", ("fiction",)),
        Mode("apoc", "Apocalyptic Shadow", ("as", "shadow")),
        Mode("aa", "Anomaly Arbitration", ("anomaly", "arbitration")),
    ),
    "zzz": (
        Mode("sd", "Shiyu Defense", ("shiyu",)),
        Mode("da", "Deadly Assault", ("assault",)),
    ),
    "genshin": (
        Mode("abyss", "Spiral Abyss", ("sa", "spiral")),
        Mode("theater", "Imaginarium Theater", ("it", "imaginarium", "theatre")),
        Mode("stygian", "Stygian Onslaught", ("so", "onslaught")),
    ),
}
COPY_LETTERS = {"hsr": ("E", "S"), "genshin": ("C", "R"), "zzz": ("M", "W")}  # ZZZ: Mindscape, W-Engine


def parse_modes(game: str, text: str | None) -> tuple[list[str], list[str]]:
    """The modes asked for, in the order typed (all of them when nothing is typed), and any words not understood."""
    known = {}
    for mode in MODES[game]:
        for name in (mode.key, *mode.aliases):
            known[name] = mode.key
    picked, unknown = [], []
    for word in re.split(r"[\s,+/]+", (text or "").lower()):
        if not word:
            continue
        if word in ("all", "every"):
            picked += [m.key for m in MODES[game]]
        elif word in known:
            picked.append(known[word])
        else:
            unknown.append(word)
    if not picked and not unknown:
        picked = [m.key for m in MODES[game]]
    return list(dict.fromkeys(picked)), unknown


def copies_label(game: str, member: Member) -> str:
    """'E2S1', 'C0R5', 'M6P1'; just 'E2' when the weapon isn't known."""
    char, weapon = COPY_LETTERS[game]
    text = f"{char}{member.copies}" if member.copies is not None else ""
    if member.weapon_copies is not None:
        text += f"{weapon}{member.weapon_copies}"
    return text


def fill_copies(records: list[Record], builds: list[CharacterBuild]) -> None:
    """Fills in each character's weapon copies (copies, where the record left them out, and the outfit they wear)
    from their builds."""
    by_id = {b.character_id.split("-")[0]: b for b in builds}
    for record in records:
        for team in record.teams:
            for m in team.members:
                build = by_id.get(m.id)
                if build is None:
                    continue
                if m.copies is None:
                    m.copies = build.constellation
                if build.weapon and m.weapon_copies is None:
                    m.weapon_copies = build.weapon.refinement
                if build.weapon and m.weapon_rarity is None and build.weapon.rarity:
                    # ZZZ's game data counts S as 4 and A as 3; the others count stars
                    m.weapon_rarity = build.weapon.rarity + (1 if build.game == "zzz" else 0)
                if build.outfit_icon:  # HoYoLAB's record shows the default look; the build knows the outfit
                    m.icon_url = build.outfit_icon


def _num(value) -> str:
    return f"{int(value):,}"


def _stars(n: int, of: int | None = None) -> str:
    return f"{n} / {of}" if of else str(n)


def _hsr_member(c) -> Member:
    return Member(str(c.id), c.icon, c.level, c.rarity, c.rank)


def _zzz_member(c) -> Member:
    return Member(str(c.id), c.icon, c.level, 5 if c.rarity == "S" else 4, c.mindscape)


def _bangboo(run) -> Member | None:
    b = getattr(run, "bangboo", None)
    return Member(str(b.id), b.icon, b.level, 5 if b.rarity == "S" else 4) if b else None


def _gi_member(c, copies: int | None = None) -> Member:
    return Member(str(c.id), c.icon, getattr(c, "level", 0), c.rarity, copies)


def _node_label(i: int) -> str:
    return "Starward" if i == 3 else f"Node {i}"  # the third node is Starward mode, when it was played


def _nodes(floor, count: int = 3) -> list:
    return [n for n in (getattr(floor, f"node_{i}", None) for i in range(1, count + 1)) if n is not None]


def _top_floor(floors):
    """The deepest floor that was played (HoYoLAB lists the deepest first)."""
    played = [f for f in floors if _nodes(f)]
    return played[0] if played else None


def _floor_no(name: str) -> str:
    """'Memory of Chaos (12)' -> '12'."""
    found = re.findall(r"\d+", name or "")
    return found[-1] if found else name


def _roman(name: str) -> str:
    """A floor's number as the game writes it: 'Crossing the Afterlife (XII)Starward Mode' -> 'XII', '(12)' -> 'XII'."""
    if found := re.search(r"\(([IVXL]+)\)", name or ""):
        return found[1]
    n = _floor_no(name)
    if not n.isdigit():
        return n
    n, out = int(n), ""
    for value, letters in ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= value:
            out, n = out + letters, n - value
    return out


def _moc_floors(floors) -> list[tuple[str, int, int, bool]]:
    """Each floor played, shallowest first, with its own stars (without Starward's) and cycles."""
    out = []
    for f in reversed(list(floors or ())):
        quick = bool(getattr(f, "is_quick_clear", False))
        if not (_nodes(f) or quick):
            continue
        stars = (getattr(f, "star_num", 0) or 0) - (getattr(f, "starward_stars", 0) or 0)
        out.append((_roman(f.name), max(0, min(stars, 3)), getattr(f, "round_num", 0) or 0, quick))
    return out


def _season(seasons, fallback: str = "") -> str:
    for s in seasons or ():
        if getattr(s, "name", ""):
            return s.name
    return fallback


def _day(when) -> dt.date | None:
    """A season's start or end as the date it shows in game. HoYoLAB's calendar-style times (Star Rail, ZZZ) are
    already the server's own clock; Unix times are moved 8 hours on, which lands every server's 4:00 reset on its
    own date."""
    if when is None:
        return None
    if isinstance(when, (int, float, str)):
        when = dt.datetime.fromtimestamp(int(when), tz=dt.timezone.utc)
    if not isinstance(when, dt.datetime):  # Star Rail's PartialTime
        return dt.date(when.year, when.month, when.day)
    if when.utcoffset() == dt.timedelta(0):
        when = when + dt.timedelta(hours=8)
    return when.date()


def _dates(start, end) -> str:
    """'6 Oct – 17 Nov', the season's rotation; empty when HoYoLAB leaves it out."""
    try:
        a, b = _day(start), _day(end)
    except Exception:  # an odd shape; better no dates than no record
        log.exception("couldn't read season dates %r - %r", start, end)
        return ""
    if not (a and b) or a.year < 2000:
        return ""
    return f"{a.day} {a:%b} – {b.day} {b:%b}"


def _with_dates(rec: Record, start, end) -> Record:
    """Puts the rotation's dates in the season line, after its name."""
    if dates := _dates(start, end):
        rec.season = f"{rec.season} · {dates}" if rec.season else dates
    return rec


def _dated(span: Callable[[Any], tuple[Any, Any]]):
    """A reader whose record gets its rotation's dates, from span(data) -> (start, end)."""
    def wrap(read: Callable[[Any], Record]) -> Callable[[Any], Record]:
        def reader(data) -> Record:
            rec = read(data)
            try:
                start, end = span(data)
            except Exception:  # missing in this answer
                return rec
            return _with_dates(rec, start, end)
        reader.__name__ = read.__name__
        return reader
    return wrap


def _first_season(data):
    season = next(iter(data.seasons or ()), None)
    return (season.begin_time, season.end_time) if season else (None, None)


def _starward(rec: Record, data, floor=None) -> None:
    """Starward Mode's stars: the shown floor's own count, else the season's; shown as 0 when Starward was played
    without earning any."""
    floor_stars, total = getattr(floor, "starward_stars", 0) or 0, getattr(data, "starward_stars", 0) or 0
    log.info("%s starward stars: floor %s, season %s", rec.mode, floor_stars, total)
    played = getattr(floor, "has_starward_mode", False) or len(_nodes(floor)) > 2 if floor is not None else False
    if (stars := max(floor_stars, total)) or played:
        # HoYoLAB sends a single star for a cleared Starward (floor 12's star_num 4 = 3 + 1), while the game shows
        # three: Syphex's 3-star clear came back as extra_star_num 1 in all three modes.
        rec.headline.insert(1, ("Starward", str(3 if stars == 1 else stars)))


# Not attempted yet ---------------------------------------------------------------------------------------------
#
# A mode the player hasn't played this season still shows the season's deepest floor / final battles from the game
# data: each node with its enemies and HP, and a "NOT ATTEMPTED YET" plate in place of its team and results; the
# header's totals read DASH. A node left out of a run that was played (node 2, Starward, Adversity Mode, a knight)
# gets the same plate. These teams carry attempted=False; settle (after the game data's lookup) drops any the game
# data doesn't know, and a record with nothing left keeps its "No ... runs this season yet." message.

DASH = "—"  # a total not reached yet
TOP_FLOOR = {"moc": 12, "pf": 4, "apoc": 4}  # the deepest floor / difficulty, shown when none was played


def untried(label: str, key: str, **kw) -> Team:
    """A node / battle of this season not played yet."""
    return Team(label, [], [], key=key, attempted=False, **kw)


def _id(value) -> str:
    """A season id as text, empty for none (HoYoLAB sends 0 for a season it has nothing on)."""
    return str(value or "").strip() if str(value or "").strip() not in ("0", "None") else ""


def _untried_floor(rec: Record, season_id, headline: list[tuple[str, str]]) -> None:
    """Nothing played this season: the deepest floor's nodes and Starward, from the game data (see hsr_enemies)."""
    rec.headline = headline
    top = TOP_FLOOR[rec.mode]
    rec.season = " · ".join(filter(None, (rec.season, f"{'Difficulty' if rec.mode == 'apoc' else 'Floor'} {_roman(str(top))}")))
    rec.teams = [untried(_node_label(i), str(i)) for i in (1, 2, 3)]
    rec.season_id = _id(season_id)
    rec.floor_id, rec.floor_no = "", top


def _untried_nodes(rec: Record) -> None:
    """The shown floor's nodes not played (node 2, or Starward), each in its place."""
    have = {t.key for t in rec.teams}
    rec.teams += [untried(_node_label(i), str(i)) for i in (1, 2, 3) if str(i) not in have]
    rec.teams.sort(key=lambda t: t.key)


def settle(record: Record) -> None:
    """After the game data's lookup (see set_enemies): drops each not-attempted team whose enemies the game data
    doesn't know (no HP, no waves), puts ZZZ's battles in their order, and clears the record's message when there's
    something to show; with nothing left, the record keeps its message, as before."""
    if all(t.attempted for t in record.teams):
        return
    if record.mode in ("sd", "da"):
        _order_battles(record)
    record.teams = [t for t in record.teams if t.attempted or t.waves or any(e.hp for e in t.enemies)]
    if record.teams:
        record.empty = None


def _order_battles(record: Record) -> None:
    """ZZZ's regular battles by their place in the game data: a not-attempted one whose place was played is dropped,
    and each is named by its place ("Battle 2", "Boss 3"). When a played battle's place isn't known, the
    not-attempted ones are all dropped (which is which can't be told)."""
    regular = [t for t in record.teams if not t.stage]
    played = [t for t in regular if t.attempted]
    if any(not t.order for t in played):
        record.teams = [t for t in record.teams if t.attempted or t.stage]
        return
    taken = {t.order for t in played}
    regular = sorted([t for t in regular if t.attempted or t.order not in taken], key=lambda t: t.order)
    word = "Battle" if record.mode == "sd" else "Boss"
    for t in regular:
        t.label = f"{word} {t.order}"
    record.teams = regular + [t for t in record.teams if t.stage]


def set_season(record: Record, season: dict) -> None:
    """The current season from the game data's season list ({"id", "name", "begin", "end"}, see hsr_enemies /
    zzz_enemies current_season), for a record HoYoLAB sent without one (or without its name and dates: then only
    when it's the same season)."""
    if record.season_id and record.season_id != _id(season.get("id")):
        return
    record.season_id = _id(season.get("id"))
    begin, end = (_when(season.get(k)) for k in ("begin", "end"))
    if record.mode in ("sd", "da"):
        record.starts = begin.date().isoformat() if begin else ""
    elif season.get("name") and not record.season.startswith(str(season["name"])):
        record.season = " · ".join(filter(None, (str(season["name"]), record.season)))  # before "Floor XII"
    if begin and end and "–" not in record.season:  # HoYoLAB's dates, when it sent them, stay
        _with_dates(record, begin, end)


def _when(text) -> dt.datetime | None:
    """'2026-12-14 04:00:00' (the server's own clock) as a datetime."""
    try:
        return dt.datetime.fromisoformat(str(text))
    except ValueError:
        return None


SERVER_HOURS = {"America": -5, "Europe": 1}  # the servers' clocks (the rest are UTC+8)


def server_now(game: str, uid: str) -> dt.datetime:
    """The time on this UID's server's clock (naive), to find the season running there."""
    from .card import server_name
    hours = SERVER_HOURS.get(server_name(game, uid) or "", 8)
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=hours)).replace(tzinfo=None)


# Star Rail -----------------------------------------------------------------------------------------------------


@_dated(_first_season)
def hsr_moc(data) -> Record:
    rec = Record("moc", "Memory of Chaos", _season(data.seasons, data.name))
    season = getattr(data, "season", None) or getattr(next(iter(data.seasons or ()), None), "id", None)
    if not data.has_data or not (floor := _top_floor(data.floors)):
        rec.empty = "No Memory of Chaos runs this season yet."
        _untried_floor(rec, season, [("Stars", f"{DASH} / 36"), ("Cycles", DASH)])
        return rec
    rec.headline = [("Stars", _stars(data.total_stars, 36)), ("Cycles", str(floor.round_num))]
    rec.floors = _moc_floors(data.floors)
    log.info("moc floors (floor, stars, cycles, quick): %s", rec.floors)
    _starward(rec, data, floor)
    for i, node in enumerate(_nodes(floor), 1):
        rec.teams.append(Team(_node_label(i), [], [_hsr_member(c) for c in node.avatars], key=_node_key(floor, node)))
    _untried_nodes(rec)
    _boss_lookup(rec, season, floor)
    return rec


@_dated(_first_season)
def hsr_pf(data) -> Record:
    rec = Record("pf", "Pure Fiction", _season(data.seasons))
    season = next(iter(data.seasons or ()), None)
    season_id = getattr(season, "id", None) or getattr(data, "season_id", None)
    if not data.has_data or not (floor := _top_floor(data.floors)):
        rec.empty = "No Pure Fiction runs this season yet."
        _untried_floor(rec, season_id, [("Stars", f"{DASH} / 12"), ("Score", DASH)])
        return rec
    nodes = _nodes(floor)
    total = sum(n.score for n in nodes)
    rec.headline = [("Stars", _stars(data.total_stars, 12)), ("Score", _num(total))]
    _starward(rec, data, floor)
    for i, node in enumerate(nodes, 1):
        rec.teams.append(Team(_node_label(i), [("score", _num(node.score))], [_hsr_member(c) for c in node.avatars],
                              key=_node_key(floor, node)))
    _untried_nodes(rec)
    _boss_lookup(rec, season_id, floor)
    return rec


@_dated(_first_season)
def hsr_apoc(data) -> Record:
    rec = Record("apoc", "Apocalyptic Shadow", _season(data.seasons))
    season = next(iter(data.seasons or ()), None)  # HoYoLAB sends this season's bosses with it, without level or HP
    if not data.has_data or not (floor := _top_floor(data.floors)):
        rec.empty = "No Apocalyptic Shadow runs this season yet."
        _untried_floor(rec, getattr(season, "id", None), [("Stars", f"{DASH} / 12"), ("Score", DASH)])
    else:
        nodes = _nodes(floor)
        total = sum(n.score for n in nodes)
        rec.headline = [("Stars", _stars(data.total_stars, 12)), ("Score", _num(total))]
        _starward(rec, data, floor)
        for i, node in enumerate(nodes, 1):
            chips = [("score", _num(node.score))] + ([] if node.boss_defeated else [("text", "boss not defeated")])
            rec.teams.append(Team(_node_label(i), chips, [_hsr_member(c) for c in node.avatars], key=_node_key(floor, node)))
        _untried_nodes(rec)
        _boss_lookup(rec, getattr(season, "id", None), floor)
    bosses = {"1": "upper_boss", "2": "lower_boss", "3": "starward_boss"}
    for team in rec.teams:
        if boss := getattr(season, bosses.get(team.key, ""), None):
            team.enemies = [Enemy(getattr(boss, "name", "") or "", getattr(boss, "icon", None) or None)]
    return rec


def _aa_record(data):
    """The season shown: the first one played, else the first HoYoLAB lists (the current one, not played yet)."""
    records = list(getattr(data, "records", None) or ())
    return next((r for r in records if r.has_data), records[0] if records else None)


@_dated(lambda d: (_aa_record(d).season.begin_time, _aa_record(d).season.end_time))
def hsr_aa(data) -> Record:
    rec = Record("aa", "Anomaly Arbitration")
    record = _aa_record(data)
    if record is None:
        rec.empty = "No Anomaly Arbitration runs yet."
        return rec
    rec.season = record.season.name
    rec.season_id = str(getattr(record.season, "id", "") or "")  # Hakushin's peak file, to look the enemies up by
    mobs = {m.id: m for m in record.mini_bosses}
    knights = [m for m in record.mini_boss_records if m.has_data]  # the header has the knights only; the King's
    rec.headline = [("Stars", str(record.mini_boss_stars)),       # numbers sit beside its own box
                    ("Cycles", str(sum(m.cycles_used for m in knights)))]
    if not record.has_data:
        rec.empty = "No Anomaly Arbitration runs yet."
        rec.headline = [("Stars", DASH), ("Cycles", DASH)]
    order = [m.id for m in record.mini_boss_records] or [m.id for m in record.mini_bosses]
    played = {m.id: m for m in record.mini_boss_records}
    for i, mob_id in enumerate(order, 1):
        info, mob = mobs.get(mob_id), played.get(mob_id)
        foes = [Enemy(info.name, getattr(info, "icon", None) or None)] if info else []
        key = f"{mob_id}|K{i}"
        if mob is not None and mob.has_data:
            rec.teams.append(Team(f"Knight {_roman(str(i))}", [("stars", f"{mob.stars}/3"), ("cycles", str(mob.cycles_used))],
                                  [_hsr_member(c) for c in mob.characters], key=key, enemies=foes))
        else:
            rec.teams.append(untried(f"Knight {_roman(str(i))}", key, enemies=foes))
    boss = record.boss_record
    boss_info = getattr(record, "boss", None)
    king_foes = [Enemy(boss_info.name, getattr(boss_info, "icon", None) or None)] if boss_info else []
    if boss and boss.has_data:
        hard = bool(boss.is_hard_mode)
        boss_id = getattr(boss, "id", "") or getattr(boss_info, "id", "")
        king = Team("Plight" if hard else "Standard", [("stars", f"{boss.stars}/3")],
                    [_hsr_member(c) for c in boss.characters], stage="King",
                    left=[("Cycles", str(boss.cycles_used))], plight=hard,
                    key=f"{boss_id}:plight|PLIGHT" if hard else f"{boss_id}|KING", enemies=king_foes)
        medal_type = getattr(boss, "medal_type", "") or (data.summary.medal_type if data.summary else "")
        if medal_type:
            king.right = [("Rank", medal_type.replace("_", " ").title())]
            rec.medal = getattr(boss, "medal_icon", None) or getattr(data.summary, "medal_icon", None) or None
        rec.teams.append(king)
    elif boss_info is not None:  # the King not played: on its standard mode
        rec.teams.append(untried("Standard", f"{getattr(boss_info, 'id', '')}|KING", stage="King", enemies=king_foes))
    return rec


# Zenless Zone Zero ---------------------------------------------------------------------------------------------


def _clock(seconds: int | None) -> str:
    return f"{seconds // 60}:{seconds % 60:02d}" if seconds else ""


@_dated(lambda d: (d.begin_time, d.end_time))
def zzz_sd(data) -> Record:
    rec = Record("sd", "Shiyu Defense")
    brief = getattr(data, "brief_info", None)
    if brief is not None or hasattr(data, "fifth_frontier"):  # the current Shiyu Defense (v2): a score and a ranking
        rec.season_id = _id(getattr(data, "schedule_id", ""))
        fifth = getattr(data, "fifth_frontier", None)
        layers = list(getattr(fifth, "layers", None) or ())
        if brief is None or not layers:
            rec.empty = "No Shiyu Defense runs this season yet."
            rec.headline = [("Score", DASH), ("Top", DASH)]
            rec.teams = [untried(f"Battle {i}", f"battle:{i}", order=i) for i in (1, 2, 3)]
            return rec
        rec.headline = [("Score", _num(brief.score)), ("Rating", brief.rating or "-"), ("Top", brief.rank_percent)]
        if brief.total_clear_time:
            rec.headline.append(("Time", _clock(brief.total_clear_time)))
        for i, layer in enumerate(layers, 1):
            chips = [("rating", layer.rating), ("score", _num(layer.score))]
            if layer.clear_time:
                chips.append(("time", _clock(layer.clear_time)))
            boss = getattr(layer, "boss_icon", None)  # HoYoLAB sends the boss's picture only, without its name
            place = int(getattr(layer, "id", 0) or 0) % 10  # 62061052: the final frontier's second battle
            rec.teams.append(Team(f"Battle {i}", chips, [_zzz_member(c) for c in layer.characters], bangboo=_bangboo(layer),
                                  key=str(getattr(layer, "id", "")), enemies=[Enemy("", boss)] if boss else [],
                                  order=place if 1 <= place <= 3 else 0))
        rec.teams += [untried(f"Battle {i}", f"battle:{i}", order=i) for i in (1, 2, 3) if len(layers) < 3]
        return rec
    # The older Shiyu Defense (v1): floors with a rating each
    if not data.has_data or not data.floors:
        rec.empty = "No Shiyu Defense runs this season yet."
        return rec
    floor = data.floors[0]
    rec.headline = [("Deepest", str(data.max_floor)), ("S ratings", str(data.ratings.get("S", 0)))]
    rec.season = f"{floor.name} · {floor.rating}"
    for i, node in enumerate((floor.node_1, floor.node_2), 1):
        seconds = getattr(node, "battle_time", None) and int(node.battle_time.total_seconds())
        rec.teams.append(Team(_node_label(i), [("time", _clock(seconds))] if seconds else [],
                              [_zzz_member(c) for c in node.characters]))
    return rec


def _node_key(floor, node) -> str:
    """Which of the floor's nodes this is: "1", "2", or "3" for Starward."""
    return next((str(i) for i in (1, 2, 3) if getattr(floor, f"node_{i}", None) is node), "")


def _boss_lookup(rec: Record, season, floor) -> None:
    """Notes the season and floor, so the enemies can be looked up (see hsr_enemies)."""
    rec.season_id = str(season or "")
    rec.floor_id = str(getattr(floor, "id", "") or "")
    rec.floor_no = floor_number(getattr(floor, "name", ""))


def _elements(value) -> list[str]:
    """A boss's weaknesses or resistances as the game data's file has them: a list of element names."""
    return [str(v) for v in value if isinstance(v, str) and v] if isinstance(value, list) else []


def set_enemies(record: Record, found: dict[str, list[dict]]) -> None:
    """Gives each node its enemies from the game data (see hsr_enemies and zzz_enemies), in place of HoYoLAB's
    (picture and name only). A team's key may name several ways to find it, split by "|" (Anomaly Arbitration: the
    maze id, then the knight's place; Deadly Assault: the boss's name, then its place). Star Rail's waves come under
    "_waves", by the same keys."""
    def made(e: dict) -> Enemy:
        return Enemy(e.get("name") or "", e.get("art"), int(e.get("level") or 0), int(e.get("hp") or 0),
                     int(e.get("bars") or 1), [float(r) for r in e.get("phases") or ()],
                     float(e["change"]) if e.get("change") is not None else None,
                     str(e.get("prev_season") or ""), [float(v) for v in e.get("voracity") or () if isinstance(e.get("voracity"), list)],
                     int(e.get("corrosion") or 0), str(e.get("rank") or ""), e.get("icon") or None, int(e.get("count", 1) or 0),
                     bool(e.get("summon")), bool(e.get("innate")), str(e.get("prev_version") or ""),
                     _elements(e.get("weak")), _elements(e.get("resist")))

    waves = found.get("_waves") if isinstance(found.get("_waves"), dict) else {}
    for team in record.teams:
        keys = [k for k in team.key.split("|") if k and k != "_waves"]
        enemies = next((found[k] for k in keys if found.get(k)), None)
        if enemies:
            team.enemies = [made(e) for e in enemies]
            if record.mode == "da" and not team.stage and team.attempted:  # which of the three bosses it is
                team.order = next((int(p) for p in ("1", "2", "3") if found.get(p) and found[p][0] == enemies[0]), 0)
        if shown := next((waves[k] for k in keys if waves.get(k)), None):
            team.waves = [Wave([made(e) for e in w.get("enemies") or () if isinstance(e, dict)], bool(w.get("endless")),
                               int(w.get("waves") or 0)) for w in shown if isinstance(w, dict)]
            for foe in (f for w in team.waves for f in w.enemies):  # the boss's HP change, now shown in its row
                if seen := next((e for e in team.enemies if e.change is not None and (e.name, e.hp) == (foe.name, foe.hp)), None):
                    foe.change, foe.prev_season, foe.prev_version = seen.change, seen.prev_season, seen.prev_version


def _da_team(c, label: str, place: str) -> Team:
    """A Deadly Assault boss's team, its boss from HoYoLAB (picture and name) until the game data's is found. place:
    "1" to "3" for the regular bosses by order, "adversity" for Adversity Mode's."""
    name = getattr(c.boss, "name", "") or ""
    named = f"{'adversity-name' if place == 'adversity' else 'name'}:{name_key(name)}" if name_key(name) else ""
    return Team(label, [("stars", f"{c.star}/3"), ("score", _num(c.score))], [_zzz_member(a) for a in c.agents],
                stage="Adversity Mode" if place == "adversity" else "", bangboo=_bangboo(c),
                key="|".join(filter(None, (named, place))), enemies=[Enemy(name, getattr(c.boss, "icon", None) or None)])


@_dated(lambda d: (d.start_time, d.end_time))
def zzz_da(data) -> Record:
    rec = Record("da", "Deadly Assault")
    rec.season_id = _id(getattr(data, "id", ""))
    start = getattr(data, "start_time", None)
    rec.starts = start.date().isoformat() if isinstance(start, dt.datetime) and start.year > 2000 else ""
    if not data.has_data or not data.challenges:
        rec.empty = "No Deadly Assault runs this season yet."
        rec.headline = [("Score", DASH), ("Stars", DASH), ("Top", DASH)]
        rec.teams = [untried(f"Boss {i}", str(i), order=i) for i in (1, 2, 3)]
        rec.teams.append(untried("Adversity", "adversity", stage="Adversity Mode"))
        return rec
    # The header has the three regular bosses only; Adversity Mode's numbers sit beside its own box
    rec.headline = [("Score", _num(sum(c.score for c in data.challenges))), ("Stars", str(sum(c.star for c in data.challenges))),
                    ("Top", data.rank_percent)]
    for i, c in enumerate(data.challenges, 1):
        rec.teams.append(_da_team(c, f"Boss {i}", str(i)))
    for c in getattr(data, "hard_challenges", None) or ():  # Adversity Mode, the extra boss
        team = _da_team(c, "Adversity", "adversity")
        team.chips = [("score", _num(c.score))]
        team.left = [("Stars", f"{c.star}/3")]
        if getattr(data, "hard_rank_percent", None):
            team.right = [("Top", data.hard_rank_percent)]
        rec.teams.append(team)
    if len(data.challenges) < 3:  # the bosses not fought: which they are is told by their place (see settle)
        rec.teams[len(data.challenges):len(data.challenges)] = [untried(f"Boss {i}", str(i), order=i) for i in (1, 2, 3)]
    if not getattr(data, "hard_challenges", None):  # Adversity Mode not played
        rec.teams.append(untried("Adversity", "adversity", stage="Adversity Mode"))
    return rec


# Genshin Impact ------------------------------------------------------------------------------------------------


@_dated(lambda d: (d.start_time, d.end_time))
def gi_abyss(data) -> Record:
    rec = Record("abyss", "Spiral Abyss")
    floors = [f for f in data.floors if f.chambers]
    if not data.unlocked or not floors:
        rec.empty = "No Spiral Abyss runs this season yet."
        return rec
    floor = floors[-1]  # the deepest
    rec.headline = [("Stars", _stars(data.total_stars, 36)), ("Deepest", data.max_floor), ("Battles", str(data.total_battles))]
    rec.season = f"Floor {floor.floor} · {floor.stars} / {floor.max_stars}★"
    for chamber in floor.chambers:
        for battle in chamber.battles:
            half = "First half" if battle.half == 1 else "Second half"
            rec.teams.append(Team(f"{floor.floor}-{chamber.chamber} · {half}", [("stars", f"{chamber.stars}/3")],
                                  [_gi_member(c) for c in battle.characters]))
    return rec


THEATER_MODES = {1: "Easy", 2: "Normal", 3: "Hard", 4: "Visionary", 5: "Lunar"}


@_dated(lambda d: (lambda r: (r.schedule.start_time, r.schedule.end_time))(next(x for x in d.datas if x.has_data)))
def gi_theater(data) -> Record:
    rec = Record("theater", "Imaginarium Theater")
    run = next((d for d in data.datas if d.has_data), None)
    if not data.unlocked or run is None:
        rec.empty = "No Imaginarium Theater runs this season yet."
        return rec
    stats = run.stats
    rec.headline = [("Act", str(stats.best_record)), ("Medals", str(stats.medal_num)),
                    ("Mode", THEATER_MODES.get(int(stats.difficulty), str(stats.difficulty)))]
    for act in list(run.acts)[-2:]:  # the last two acts reached
        rec.teams.append(Team(f"Act {act.round_id}", [("stars", "1/1" if act.medal_obtained else "0/1")],
                              [_gi_member(c) for c in act.characters]))
    return rec


@_dated(lambda d: (lambda s: (s.season.start_at, s.season.end_at))(next(x for x in d if x.single_player.has_data)))
def gi_stygian(data) -> Record:
    rec = Record("stygian", "Stygian Onslaught")
    season = next((s for s in data if s.single_player.has_data), None)
    if season is None:
        rec.empty = "No Stygian Onslaught runs this season yet."
        return rec
    run = season.single_player
    rec.season = season.season.name
    if run.best_record:
        rec.headline = [("Difficulty", str(run.best_record.difficulty)), ("Time", f"{run.best_record.time_used}s")]
    for c in run.challenges:
        rec.teams.append(Team(c.name or c.enemy.name, [("time", f"{c.time_used}s")],
                              [_gi_member(m, m.constellation) for m in c.team]))
    return rec


# Reading them --------------------------------------------------------------------------------------------------

READERS: dict[str, tuple[Callable[[genshin.Client, int], Awaitable[Any]], Callable[[Any], Record]]] = {
    "moc": (lambda c, uid: c.get_starrail_challenge(uid), hsr_moc),
    "pf": (lambda c, uid: c.get_starrail_pure_fiction(uid), hsr_pf),
    "apoc": (lambda c, uid: c.get_starrail_apc_shadow(uid), hsr_apoc),
    "aa": (lambda c, uid: c.get_anomaly_arbitration(uid, schedule_type=1), hsr_aa),
    "sd": (lambda c, uid: c.get_shiyu_defense(uid), zzz_sd),
    "da": (lambda c, uid: c.get_deadly_assault(uid), zzz_da),
    "abyss": (lambda c, uid: c.get_spiral_abyss(uid), gi_abyss),
    "theater": (lambda c, uid: c.get_imaginarium_theater(uid), gi_theater),
    "stygian": (lambda c, uid: c.get_stygian_onslaught(uid), gi_stygian),
}


def mode_title(game: str, key: str) -> str:
    return next(m.title for m in MODES[game] if m.key == key)


async def read_records(client: genshin.Client, game: str, uid: int, modes: list[str]) -> list[Record]:
    """Each mode asked for, read at the same time. A mode HoYoLAB won't give stays in the list with the reason as
    `empty`; errors that stop every mode (a private Battle Chronicle, an expired login) are raised."""
    async def one(key: str) -> Record:
        fetch, convert = READERS[key]
        try:
            return convert(await fetch(client, uid))
        except (genshin.DataNotPublic, genshin.InvalidCookies, genshin.AccountNotFound, genshin.TooManyRequests):
            raise
        except genshin.GenshinException as exc:
            log.warning("HoYoLAB %s %s for %s: %s", game, key, uid, exc)
            return Record(key, mode_title(game, key), empty="HoYoLAB didn't return this mode.")
        except Exception:
            log.exception("Could not read %s %s for %s", game, key, uid)
            return Record(key, mode_title(game, key), empty="Couldn't read this mode right now.")

    return list(await asyncio.gather(*(one(k) for k in modes)))
