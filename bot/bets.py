"""Bets: the owner opens one bet per server with /bet-create, people on the access list answer it with /bet (and may
change their answer by betting again). At the closing time the answers lock and the bot posts everyone's answer; the
bet stays, locked, until the owner announces the winner with /bet-close (or calls it off with /bet-cancel).

The bets by server ID to a small JSON file, so a restart doesn't lose them. Everything here is free of
Discord calls, so the rules can be tested; bot/main.py does the posting."""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import discord

log = logging.getLogger("hoyo-bot")

MAX_TITLE = 256  # an embed title's limit
MAX_DESCRIPTION = 2000
MAX_ANSWER = 200
MAX_AHEAD = dt.timedelta(days=366)
EUROPE = dt.timezone(dt.timedelta(hours=1), "Europe server time")  # the games' Europe server clock (UTC+1)

UNITS = {"w": 604800, "week": 604800, "weeks": 604800, "d": 86400, "day": 86400, "days": 86400,
         "h": 3600, "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600,
         "m": 60, "min": 60, "mins": 60, "minute": 60, "minutes": 60}
DURATION_PART = re.compile(r"(\d+)\s*([a-z]+)")
DURATION = re.compile(r"^(?:\d+\s*[a-z]+\s*)+$")
ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?:(?:\s+|T)(\d{1,2})[:.](\d{2}))?$")
DOTTED = re.compile(r"^(\d{1,2})\.(\d{1,2})(?:\.(\d{4}|\d{2})?)?(?:\s+(\d{1,2})[:.](\d{2}))?$")
CLOCK = re.compile(r"^(\d{1,2}):(\d{2})$")

CLOSES_HELP = ("Give the closing time as a duration like `2d`, `5h`, `1d 12h` or `30m`, or a date like "
               "`2026-12-14 20:00` or `14.12. 20:00`.")


class BetError(ValueError):
    """A rule was broken; the message is what to tell the person."""


def parse_duration(text: str) -> dt.timedelta | None:
    """"2d", "5h", "1d 12h", "30m", "2 days" as a timedelta; None when it isn't a duration."""
    text = text.strip().lower()
    if not DURATION.match(text):
        return None
    seconds = 0
    for amount, unit in DURATION_PART.findall(text):
        if unit not in UNITS:
            return None
        seconds += int(amount) * UNITS[unit]
    return dt.timedelta(seconds=seconds)


def _date(text: str, now: dt.datetime) -> dt.datetime | None:
    """A date and time someone typed, in now's time zone; None when it isn't one. A date without a time means the end
    of that day, a date without a year the next one to come, a time alone the next time the clock shows it."""
    tz = now.tzinfo
    try:
        if found := ISO.match(text):
            y, mo, d, h, mi = (int(g) if g else None for g in found.groups())
            if h is None:
                return dt.datetime(y, mo, d, 23, 59, tzinfo=tz)
            return dt.datetime(y, mo, d, h, mi, tzinfo=tz)
        if found := DOTTED.match(text):
            d, mo, y, h, mi = (int(g) if g else None for g in found.groups())
            h, mi = (23, 59) if h is None else (h, mi)
            if y is None:
                when = dt.datetime(now.year, mo, d, h, mi, tzinfo=tz)
                return when if when > now else when.replace(year=now.year + 1)
            return dt.datetime(y + 2000 if y < 100 else y, mo, d, h, mi, tzinfo=tz)
        if found := CLOCK.match(text):
            when = now.replace(hour=int(found[1]), minute=int(found[2]), second=0, microsecond=0)
            return when if when > now else when + dt.timedelta(days=1)
    except ValueError:  # 31.02., 25:00 and the like
        raise BetError(f"\"{text}\" isn't a real date or time. {CLOSES_HELP}") from None
    return None


def parse_closes(text: str | None, now: dt.datetime, tz: dt.tzinfo | None = None) -> dt.datetime:
    """When a bet closes, from a duration ("1d 12h") or a date and time read in tz (default Europe server time).
    Returns an aware datetime in UTC; raises BetError when it can't be read, is in the past or too far ahead."""
    text = " ".join((text or "").split())
    if not text:
        raise BetError(CLOSES_HELP)
    now = now.astimezone(dt.timezone.utc)
    if (delta := parse_duration(text)) is not None:
        when = now + delta
    elif (local := _date(text, now.astimezone(tz or EUROPE))) is not None:
        when = local.astimezone(dt.timezone.utc)
    else:
        raise BetError(f"I can't read \"{text}\" as a time. {CLOSES_HELP}")
    if when <= now + dt.timedelta(seconds=30):
        raise BetError(f"That's in the past (<t:{int(when.timestamp())}:F>). Pick a time in the future.")
    if when - now > MAX_AHEAD:
        raise BetError("That's more than a year away. Pick a closer time.")
    return when.replace(microsecond=0)


def clean(text: str | None) -> str:
    """Text on one line, without runs of spaces."""
    return " ".join((text or "").split())


@dataclass
class Bet:
    title: str
    description: str
    closes: int  # Unix time
    channel: int
    creator: int
    created: int
    answers: dict[str, str] = field(default_factory=dict)  # Discord user ID -> answer, in the order they joined
    locked: bool = False  # the closing time passed (or /bet-close came first): no more answers, waiting for a winner
    posted: bool = False  # everyone's answers were posted when it locked

    def is_open(self, now: dt.datetime) -> bool:
        """Whether answers are still taken: not locked and before the closing time."""
        return not self.locked and now.timestamp() < self.closes


def stamp(timestamp: int) -> str:
    """A Discord timestamp: everyone sees it in their own time zone, with a countdown."""
    return f"<t:{timestamp}:F> (<t:{timestamp}:R>)"


def announcement(bet: Bet) -> str:
    """The text under the pings."""
    return f"**New bet!** You have until {stamp(bet.closes)} to decide."


HOW_TO = ("Join with `/bet answer:<your answer>`. Changed your mind? Just use `/bet` again before the closing time: your"
          " new answer replaces the old one. At the closing time the answers lock and everyone's answer is shown;"
          " then the owner announces the winner with `/bet-close`.")


def announcement_embed(bet: Bet, creator_name: str) -> discord.Embed:
    embed = discord.Embed(title=bet.title, description=bet.description or None, color=0xE0A030)
    embed.add_field(name="Answers lock", value=stamp(bet.closes), inline=False)
    embed.add_field(name="How to bet", value=HOW_TO, inline=False)
    embed.set_footer(text=f"Bet made by {creator_name}. Only one bet runs at a time.")
    return embed


def _chunks(head: str, lines: list[str], limit: int = 2000) -> list[str]:
    """head, then each line, split into messages that fit Discord's limit (never in the middle of a line)."""
    chunks, text = [], head[:limit]
    for line in lines:
        line = line[:limit]
        if len(text) + len(line) + 1 > limit:
            chunks.append(text)
            text = line
        else:
            text += "\n" + line
    chunks.append(text)
    return chunks


def _answer_lines(bet: Bet) -> list[str]:
    return [f"<@{uid}>: {answer}" for uid, answer in bet.answers.items()]


def _count(bet: Bet) -> str:
    count = len(bet.answers)
    return "Nobody joined this bet." if not count else f"{count} {'person' if count == 1 else 'people'} answered:"


LOCKED_FOOTER = "The owner will announce the winner with `/bet-close`."


def locked_post(bet: Bet, limit: int = 2000) -> list[str]:
    """The post when the answers lock: the title, each person's answer, and that the winner comes later."""
    lines = _answer_lines(bet) + ([LOCKED_FOOTER] if bet.answers else [])
    return _chunks(f"**Answers locked: {bet.title}**\n{_count(bet)}", lines, limit)


MENTION = re.compile(r"<@!?(\d+)>")


def parse_mentions(text: str | None) -> list[int]:
    """The users @mentioned in a text option (<@id> or <@!id>), once each and in the order written."""
    return list(dict.fromkeys(int(m) for m in MENTION.findall(text or "")))


def winner_ids(bet: Bet, user_ids) -> list[int]:
    """The winners, once each and in the order given; raises BetError naming those who didn't join the bet."""
    winners = list(dict.fromkeys(int(u) for u in user_ids))
    missing = [u for u in winners if str(u) not in bet.answers]
    if not bet.answers:
        raise BetError(f"Nobody joined **{bet.title}**, so there's no one to win it. Call it off with `/bet-cancel`.")
    if missing:
        shown = ", ".join(f"<@{u}>" for u in missing[:30]) + (f" and {len(missing) - 30} more" if len(missing) > 30 else "")
        raise BetError(shown + f" didn't join **{bet.title}**, so"
                       f" {'they' if len(missing) > 1 else 'that person'} can't win it. Pick winners from the people"
                       " who answered.")
    return winners


def _list_lines(start: str, items: list[str], limit: int = 2000) -> list[str]:
    """start followed by the items joined with ", ", broken into lines that each fit limit (between items, so a long
    list carries on in the next line, and message, instead of being cut off)."""
    lines, line = [], start
    for i, item in enumerate(items):
        piece = item + ("," if i < len(items) - 1 else "")
        if line.strip() and len(line) + 1 + len(piece) > limit:
            lines.append(line)
            line = piece
        else:
            line += ("" if line == start else " ") + piece
    lines.append(line)
    return lines


def closed_post(bet: Bet, winners: list[int], limit: int = 2000) -> list[str]:
    """The post when the owner names the winners: who won and their answer, then everyone's answers (or, when they
    were already posted at the lock, a short line saying so). Any number of winners is split over messages."""
    head = f"**Bet closed: {bet.title}**"
    if len(winners) == 1:
        lines = [f"\N{TROPHY} Winner: <@{winners[0]}>", f"Winning answer: {bet.answers[str(winners[0])]}"]
    else:
        lines = (_list_lines("\N{TROPHY} Winners: ", [f"<@{u}>" for u in winners], limit - len(head) - 1) + ["Winning answers:"]
                 + [f"<@{u}>: {bet.answers[str(u)]}" for u in winners])
    if bet.posted:
        lines.append("Everyone's answers were posted when the bet locked.")
    else:
        lines += [f"All answers ({len(bet.answers)}):"] + _answer_lines(bet)
    return _chunks(head, lines, limit)  # the winners line fits beside the title, so it starts the first message


class BetStore:
    """The bet of each server, by server ID, open or locked. A closed or cancelled bet is removed, so a new one can be
    made."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._bets: dict[str, Bet] = {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except (OSError, ValueError):
            log.exception("Could not read %s; starting with no bets", self.path)
            self.path.replace(self.path.with_suffix(".broken.json"))
            return
        if isinstance(data, dict):
            for guild, raw in data.items():
                try:
                    bet = Bet(**raw)
                    bet.answers = {str(u): str(a) for u, a in (bet.answers or {}).items()}
                    self._bets[str(guild)] = bet
                except TypeError:
                    log.warning("Skipping a broken bet for server %s in %s", guild, self.path)

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({g: asdict(b) for g, b in self._bets.items()}, indent=1, sort_keys=True),
                       encoding="utf-8")
        os.replace(tmp, self.path)  # atomic, so a crash never leaves half a file

    def get(self, guild_id: int) -> Bet | None:
        return self._bets.get(str(guild_id))

    def check_free(self, guild_id: int) -> None:
        """Raises BetError when the server already has a bet running."""
        if (bet := self.get(guild_id)) is not None:
            if bet.locked:
                raise BetError(f"A bet is still waiting for its winner here: **{bet.title}** (answers locked"
                               f" {stamp(bet.closes)}). Announce the winner with `/bet-close` or end it with"
                               " `/bet-cancel` first.")
            raise BetError(f"A bet is already running here: **{bet.title}**, answers lock {stamp(bet.closes)}."
                           " Only one bet can run at a time; announce its winner with `/bet-close` or end it with"
                           " `/bet-cancel`.")

    def create(self, guild_id: int, channel_id: int, creator_id: int, title: str, description: str,
               closes: dt.datetime, now: dt.datetime) -> Bet:
        self.check_free(guild_id)
        title, description = clean(title)[:MAX_TITLE], (description or "").strip()[:MAX_DESCRIPTION]
        if not title:
            raise BetError("Give the bet a title.")
        bet = Bet(title, description, int(closes.timestamp()), channel_id, creator_id, int(now.timestamp()))
        self._bets[str(guild_id)] = bet
        self._save()
        return bet

    def answer(self, guild_id: int, user_id: int, text: str, now: dt.datetime, is_owner: bool = False) -> str | None:
        """Save or replace the user's answer. Returns their previous answer, if any; raises BetError when they can't."""
        bet = self.get(guild_id)
        if bet is None:
            raise BetError("There's no bet running in this server right now.")
        if is_owner or user_id == bet.creator:
            raise BetError("You made this bet, you can't join it.")
        if not bet.is_open(now):
            raise BetError(f"Too late, the answers for **{bet.title}** are locked (since {stamp(bet.closes)})."
                           " The owner will announce the winner with `/bet-close`.")
        text = clean(text)
        if not text:
            raise BetError("Your answer is empty.")
        if len(text) > MAX_ANSWER:
            raise BetError(f"Keep your answer under {MAX_ANSWER} characters (yours has {len(text)}).")
        previous = bet.answers.get(str(user_id))
        bet.answers[str(user_id)] = text
        self._save()
        return previous

    def due(self, now: dt.datetime) -> list[int]:
        """The servers whose bet has reached its closing time but isn't locked yet."""
        return [int(g) for g, b in self._bets.items() if not b.locked and not b.is_open(now)]

    def lock(self, guild_id: int, posted: bool = False) -> Bet | None:
        """Lock the server's bet: no more answers. posted says whether everyone's answers went out with it."""
        bet = self.get(guild_id)
        if bet is not None:
            bet.locked, bet.posted = True, bet.posted or posted
            self._save()
        return bet

    def remove(self, guild_id: int) -> Bet | None:
        """Take the server's bet off (winner announced or cancelled); returns it."""
        bet = self._bets.pop(str(guild_id), None)
        if bet is not None:
            self._save()
        return bet


async def server_members(guild, user_ids, skip=()) -> tuple[list[int], int]:
    """Which of these users are members of the server, asked one by one over REST (the bot has no members intent),
    leaving out those in skip. Returns their IDs, in order, and how many weren't members (or couldn't be checked)."""
    found, missing = [], 0
    for uid in user_ids:
        if uid in skip:
            continue
        try:
            await guild.fetch_member(uid)
        except discord.NotFound:
            missing += 1
            continue
        except discord.HTTPException as exc:
            log.info("Couldn't check whether %s is in server %s: %s", uid, getattr(guild, "id", "?"), exc)
            missing += 1
            continue
        found.append(uid)
    return found, missing
