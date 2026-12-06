"""One adapter per game: turn a raw Enka.Network response into a PlayerProfile."""

import logging
import re

log = logging.getLogger("hoyo-bot")

# The name a character gets when the game data doesn't know them yet (a new release): "Agent 1601", "Character 1415"
UNNAMED = re.compile(r"^(?:Agent|Character) \d[\w-]*$")


def is_unnamed(name: str | None) -> bool:
    return bool(UNNAMED.match(name or ""))


def fmt_int(value: float) -> str:
    return f"{int(value):,}"


def fmt_pct(value: float, digits: int = 1) -> str:
    """value is a fraction: 0.623 -> '62.3%'."""
    return f"{value * 100:.{digits}f}%"


def _with_raw(build, info: dict):
    """The build, keeping the showcase entry it was read from (for /<game> ... gear_from, see bot/borrow.py)."""
    build.raw = info
    return build


def parse_each(parse, assets, entries: list, game: str) -> list:
    """Every showcase entry as a build, keeping its raw entry. An entry that can't be read is left out (and logged)
    instead of losing the whole showcase."""
    builds = []
    for entry in entries:
        try:
            builds.append(_with_raw(parse(assets, entry), entry))
        except Exception:
            log.exception("Could not read a %s showcase entry (%s)", game,
                          entry.get("avatarId") or entry.get("Id") if isinstance(entry, dict) else "?")
    return builds
