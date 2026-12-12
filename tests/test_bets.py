"""Bets: closing-time parsing, the one-bet rules, saving, the closing post and the server ping, without Discord."""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import discord

from bot import bets
from bot.access import AccessList
from bot.bets import BetError, BetStore, parse_closes, parse_duration
from bot.main import AccessGroup, bet_cancel_command, bet_command, bet_create_command, bet_status_command, post_results

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 12, 12, 0, tzinfo=UTC)
OWNER, FRIEND, OTHER, OUTSIDER = 1, 2, 3, 4
GUILD, CHANNEL = 100, 200


class ParseTest(unittest.TestCase):
    def test_durations(self):
        self.assertEqual(parse_duration("2d"), dt.timedelta(days=2))
        self.assertEqual(parse_duration("1d 12h"), dt.timedelta(hours=36))
        self.assertEqual(parse_duration("1d12h30m"), dt.timedelta(hours=36, minutes=30))
        self.assertEqual(parse_duration("2 days"), dt.timedelta(days=2))
        self.assertEqual(parse_duration("1W"), dt.timedelta(weeks=1))
        self.assertIsNone(parse_duration("14.12. 20:00"))
        self.assertIsNone(parse_duration("2 parsecs"))
        self.assertEqual(parse_closes("5h", NOW), NOW + dt.timedelta(hours=5))

    def test_dates_default_to_europe_time(self):
        # 20:00 at UTC+1 is 19:00 UTC
        self.assertEqual(parse_closes("2026-12-14 20:00", NOW), dt.datetime(2026, 12, 14, 19, 0, tzinfo=UTC))
        self.assertEqual(parse_closes("14.12. 20:00", NOW), dt.datetime(2026, 12, 14, 19, 0, tzinfo=UTC))
        self.assertEqual(parse_closes("14.12.2026 20:00", NOW), dt.datetime(2026, 12, 14, 19, 0, tzinfo=UTC))
        self.assertEqual(parse_closes("14.12.", NOW), dt.datetime(2026, 12, 14, 22, 59, tzinfo=UTC))

    def test_dates_in_owner_zone(self):
        tz = dt.timezone(dt.timedelta(hours=-5))
        self.assertEqual(parse_closes("2026-12-14 20:00", NOW, tz), dt.datetime(2026, 12, 15, 1, 0, tzinfo=UTC))

    def test_year_and_day_roll_forward(self):
        self.assertEqual(parse_closes("01.01. 10:00", NOW), dt.datetime(2027, 1, 1, 9, 0, tzinfo=UTC))
        self.assertEqual(parse_closes("10:00", NOW), dt.datetime(2026, 12, 13, 9, 0, tzinfo=UTC))  # 13:00 there now
        self.assertEqual(parse_closes("18:00", NOW), dt.datetime(2026, 12, 12, 17, 0, tzinfo=UTC))

    def test_rejects(self):
        for text in ("", "soon", "2026-12-01 20:00", "31.02. 10:00", "25:00", "400d", "0m"):
            with self.assertRaises(BetError, msg=text):
                parse_closes(text, NOW)
        with self.assertRaisesRegex(BetError, "past"):
            parse_closes("2026-12-12 12:30", NOW)  # 11:30 UTC


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "bets.json"
        self.store = BetStore(self.path)

    def tearDown(self):
        self.dir.cleanup()

    def _create(self, guild=GUILD, hours=2):
        return self.store.create(guild, CHANNEL, OWNER, "Next 5-star?", "Guess it", NOW + dt.timedelta(hours=hours), NOW)

    def test_one_bet_per_server(self):
        self._create()
        with self.assertRaisesRegex(BetError, "already running"):
            self._create()
        self._create(guild=GUILD + 1)  # another server is fine
        self.store.remove(GUILD)
        self._create()

    def test_answers_and_changes(self):
        self._create()
        self.assertIsNone(self.store.answer(GUILD, FRIEND, "  Acheron  ", NOW))
        self.assertEqual(self.store.answer(GUILD, FRIEND, "Castorice", NOW), "Acheron")
        self.assertEqual(self.store.get(GUILD).answers, {str(FRIEND): "Castorice"})
        with self.assertRaisesRegex(BetError, "can't join"):
            self.store.answer(GUILD, OWNER, "x", NOW)
        with self.assertRaisesRegex(BetError, "can't join"):
            self.store.answer(GUILD, OTHER, "x", NOW, is_owner=True)
        with self.assertRaisesRegex(BetError, "under 200"):
            self.store.answer(GUILD, OTHER, "x" * 201, NOW)
        with self.assertRaisesRegex(BetError, "Too late"):
            self.store.answer(GUILD, OTHER, "x", NOW + dt.timedelta(hours=3))
        with self.assertRaisesRegex(BetError, "no bet"):
            self.store.answer(GUILD + 1, OTHER, "x", NOW)

    def test_saved_across_restarts_and_due(self):
        self._create()
        self.store.answer(GUILD, FRIEND, "Acheron", NOW)
        again = BetStore(self.path)
        self.assertEqual(again.get(GUILD).answers, {str(FRIEND): "Acheron"})
        self.assertEqual(again.due(NOW), [])
        self.assertEqual(again.due(NOW + dt.timedelta(hours=2)), [GUILD])
        self.assertIn(str(GUILD), json.loads(self.path.read_text()))

    def test_broken_file_kept(self):
        self.path.write_text("{nope")
        with self.assertLogs("hoyo-bot", "ERROR"):
            self.assertIsNone(BetStore(self.path).get(GUILD))
        self.assertTrue(self.path.with_suffix(".broken.json").exists())


class MessageTest(unittest.TestCase):
    def _bet(self, answers):
        return bets.Bet("Title", "Desc", 1800000000, CHANNEL, OWNER, 1700000000, answers)

    def test_announcement(self):
        bet = self._bet({})
        self.assertIn("<t:1800000000:F> (<t:1800000000:R>)", bets.announcement(bet))
        embed = bets.announcement_embed(bet, "Owner")
        text = " ".join(f.value for f in embed.fields)
        self.assertIn("/bet answer:", text)
        self.assertIn("again", text)

    def test_results(self):
        self.assertIn("Nobody joined", bets.results(self._bet({}))[0])
        chunks = bets.results(self._bet({str(FRIEND): "Acheron", str(OTHER): "Castorice"}))
        self.assertEqual(chunks, ["**Bet closed: Title**\n2 people answered:\n<@2>: Acheron\n<@3>: Castorice"])
        many = bets.results(self._bet({str(10 ** 17 + i): "x" * 200 for i in range(40)}))
        self.assertGreater(len(many), 1)
        self.assertTrue(all(len(c) <= 2000 for c in many))
        self.assertEqual(sum(c.count("<@") for c in many), 40)


def _not_found():
    return discord.NotFound(SimpleNamespace(status=404, reason="Not Found"), "Unknown Member")


class _Guild:
    def __init__(self, members):
        self.id, self.members, self.asked = GUILD, set(members), []

    async def fetch_member(self, uid):
        self.asked.append(uid)
        if uid not in self.members:
            raise _not_found()
        return SimpleNamespace(id=uid)


class _Channel:
    def __init__(self):
        self.sent = []

    async def send(self, content=None, **kwargs):
        self.sent.append((content, kwargs))


class _Response:
    def __init__(self):
        self.sent, self.deferred = [], False

    async def send_message(self, content=None, **kwargs):
        self.sent.append((content, kwargs))

    async def defer(self, **kwargs):
        self.deferred = True


class _Followup(_Channel):
    pass


class _Bot:
    def __init__(self, folder, members):
        self.access = AccessList(Path(folder) / "access.json")
        self.access.owners = {OWNER}
        self.access.users = {FRIEND: "friend", OTHER: "other", OUTSIDER: "outsider"}
        self.bets = BetStore(Path(folder) / "bets.json")
        self.timezones = SimpleNamespace(get=lambda uid: None)
        self.guild = _Guild(members)
        self.channel = _Channel()

    async def fetch_guild(self, gid):
        return self.guild

    def get_channel(self, cid):
        return self.channel

    async def fetch_channel(self, cid):
        return self.channel


def _interaction(bot, user_id):
    return SimpleNamespace(client=bot, user=SimpleNamespace(id=user_id, display_name="Someone"), guild_id=GUILD,
                           channel_id=CHANNEL, response=_Response(), followup=_Followup())


def run(coro):
    return asyncio.run(coro)


class CommandTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.bot = _Bot(self.dir.name, members={OWNER, FRIEND, OTHER})

    def tearDown(self):
        self.dir.cleanup()

    def test_server_members_skips_outsiders_and_owner(self):
        found = run(bets.server_members(self.bot.guild, [FRIEND, OUTSIDER, OTHER, OWNER], skip={OWNER}))
        self.assertEqual(found, ([FRIEND, OTHER], 1))
        self.assertNotIn(OWNER, self.bot.guild.asked)

    def test_ping_server(self):
        inter = _interaction(self.bot, OWNER)
        run(AccessGroup().ping_server.callback(AccessGroup(), inter, "hello"))
        (summary, kw), (ping, ping_kw) = inter.followup.sent
        self.assertTrue(kw["ephemeral"])
        self.assertIn("Tagged 2 people", summary)
        self.assertIn("Skipped 1", summary)
        self.assertEqual(ping, "<@2> <@3>\nhello")
        self.assertNotIn("<@1>", ping)
        self.assertFalse(ping_kw["allowed_mentions"].everyone)

    def test_create_join_close(self):
        owner = _interaction(self.bot, OWNER)
        run(bet_create_command.callback(owner, "Next 5-star?", "Guess the next one", "1d 12h"))
        content, kwargs = self.bot.channel.sent[-1]
        self.assertTrue(content.startswith("<@2> <@3>\n**New bet!** You have until <t:"))
        self.assertIn("/bet answer:", kwargs["embed"].fields[1].value)
        self.assertIn("Tagged 2 people", owner.followup.sent[-1][0])
        bet = self.bot.bets.get(GUILD)
        self.assertEqual(bet.channel, CHANNEL)

        again = _interaction(self.bot, OWNER)
        run(bet_create_command.callback(again, "Another", "x", "2h"))
        self.assertIn("already running", again.response.sent[0][0])

        friend = _interaction(self.bot, FRIEND)
        run(bet_command.callback(friend, "Acheron"))
        self.assertIn("Saved your answer", friend.response.sent[0][0])
        friend = _interaction(self.bot, FRIEND)
        run(bet_command.callback(friend, "Castorice"))
        self.assertIn('from "Acheron" to "Castorice"', friend.response.sent[0][0])
        mine = _interaction(self.bot, OWNER)
        run(bet_command.callback(mine, "x"))
        self.assertIn("can't join", mine.response.sent[0][0])

        status = _interaction(self.bot, FRIEND)
        run(bet_status_command.callback(status))
        self.assertIn("1 person has joined", status.response.sent[0][0])
        self.assertIn("Castorice", status.response.sent[0][0])

        bet.closes = int(NOW.timestamp())  # make it due
        run(post_results(self.bot, GUILD))
        text, kwargs = self.bot.channel.sent[-1]
        self.assertIn("Bet closed: Next 5-star?", text)
        self.assertIn("<@2>: Castorice", text)
        self.assertFalse(kwargs["allowed_mentions"].users)
        self.assertIsNone(self.bot.bets.get(GUILD))

    def test_only_owner_creates_and_cancels(self):
        friend = _interaction(self.bot, FRIEND)
        run(bet_create_command.callback(friend, "t", "d", "2h"))
        self.assertIn("Only the bot's owner", friend.response.sent[0][0])
        self.bot.bets.create(GUILD, CHANNEL, OWNER, "t", "d", NOW + dt.timedelta(days=30), NOW)
        friend = _interaction(self.bot, FRIEND)
        run(bet_cancel_command.callback(friend))
        self.assertIsNotNone(self.bot.bets.get(GUILD))
        owner = _interaction(self.bot, OWNER)
        run(bet_cancel_command.callback(owner))
        self.assertIsNone(self.bot.bets.get(GUILD))
        self.assertIn("Bet cancelled", self.bot.channel.sent[-1][0])

    def test_past_time_refused(self):
        owner = _interaction(self.bot, OWNER)
        run(bet_create_command.callback(owner, "t", "d", "2020-01-01 10:00"))
        self.assertIn("past", owner.response.sent[0][0])
        self.assertIsNone(self.bot.bets.get(GUILD))


if __name__ == "__main__":
    unittest.main()
