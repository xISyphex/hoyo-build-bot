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
from bot.main import (AccessGroup, bet_cancel_command, bet_close_command, bet_command, bet_create_command,
                      bet_status_command, lock_bet)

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
        with self.assertRaisesRegex(BetError, "locked"):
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

    def test_lock_keeps_bet(self):
        self._create()
        self.store.answer(GUILD, FRIEND, "Acheron", NOW)
        self.store.lock(GUILD, posted=True)
        again = BetStore(self.path)
        bet = again.get(GUILD)
        self.assertTrue(bet.locked and bet.posted)
        self.assertFalse(bet.is_open(NOW))  # locked even before the closing time
        self.assertEqual(again.due(NOW + dt.timedelta(hours=3)), [])  # already locked, not due again
        with self.assertRaisesRegex(BetError, "answers for .* are locked"):
            again.answer(GUILD, OTHER, "x", NOW)
        with self.assertRaisesRegex(BetError, "waiting for its winner"):
            self._create()

    def test_old_file_without_lock_fields(self):
        self.path.write_text(json.dumps({str(GUILD): {"title": "t", "description": "", "closes": 1, "channel": 2,
                                                      "creator": 3, "created": 0, "answers": {"5": "a"}}}))
        bet = BetStore(self.path).get(GUILD)
        self.assertFalse(bet.locked or bet.posted)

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

    def test_locked_post(self):
        self.assertEqual(bets.locked_post(self._bet({})), ["**Answers locked: Title**\nNobody joined this bet."])
        chunks = bets.locked_post(self._bet({str(FRIEND): "Acheron", str(OTHER): "Castorice"}))
        self.assertEqual(chunks, ["**Answers locked: Title**\n2 people answered:\n<@2>: Acheron\n<@3>: Castorice\n"
                                  "The owner will announce the winner with `/bet-close`."])
        many = bets.locked_post(self._bet({str(10 ** 17 + i): "x" * 200 for i in range(40)}))
        self.assertGreater(len(many), 1)
        self.assertTrue(all(len(c) <= 2000 for c in many))
        self.assertEqual(sum(c.count("<@") for c in many), 40)
        self.assertTrue(many[-1].endswith("`/bet-close`."))

    def test_parse_mentions(self):
        self.assertEqual(bets.parse_mentions("<@2> <@!3>, <@4> and <@2> again"), [2, 3, 4])
        self.assertEqual(bets.parse_mentions("@a <@&5> 123456789012345678"), [])
        self.assertEqual(bets.parse_mentions(None), [])

    def test_winners(self):
        bet = self._bet({str(FRIEND): "Acheron", str(OTHER): "Castorice"})
        self.assertEqual(bets.winner_ids(bet, [FRIEND, FRIEND, OTHER]), [FRIEND, OTHER])
        with self.assertRaisesRegex(BetError, "<@4> didn't join"):
            bets.winner_ids(bet, [FRIEND, OUTSIDER])
        with self.assertRaisesRegex(BetError, "Nobody joined"):
            bets.winner_ids(self._bet({}), [FRIEND])

    def test_closed_post(self):
        bet = self._bet({str(FRIEND): "Acheron", str(OTHER): "Castorice"})
        self.assertEqual(bets.closed_post(bet, [FRIEND]), [
            "**Bet closed: Title**\n\N{TROPHY} Winner: <@2>\nWinning answer: Acheron\n"
            "All answers (2):\n<@2>: Acheron\n<@3>: Castorice"])
        bet.posted = True
        self.assertEqual(bets.closed_post(bet, [FRIEND, OTHER]), [
            "**Bet closed: Title**\n\N{TROPHY} Winners: <@2>, <@3>\nWinning answers:\n<@2>: Acheron\n<@3>: Castorice\n"
            "Everyone's answers were posted when the bet locked."])
        ids = [10 ** 17 + i for i in range(200)]
        many = bets.closed_post(self._bet({str(u): "y" * 40 for u in ids}), ids)
        self.assertGreater(len(many), 2)
        self.assertTrue(all(len(c) <= 2000 for c in many))
        self.assertTrue(many[0].startswith("**Bet closed: Title**\n\N{TROPHY} Winners: <@100000000000000000>,"))
        winners_part = "\n".join(many).split("Winning answers:")[0]
        self.assertEqual(winners_part.count("<@"), 200)
        self.assertEqual("\n".join(many).count("<@"), 600)  # winners line, winning answers, all answers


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
        self.assertEqual(self.bot.bets.due(dt.datetime.now(UTC)), [GUILD])
        run(lock_bet(self.bot, GUILD))
        text, kwargs = self.bot.channel.sent[-1]
        self.assertIn("Answers locked: Next 5-star?", text)
        self.assertIn("<@2>: Castorice", text)
        self.assertIn("/bet-close", text)
        self.assertFalse(kwargs["allowed_mentions"].users)
        bet = self.bot.bets.get(GUILD)
        self.assertTrue(bet.locked and bet.posted)  # kept, waiting for the winner
        self.assertEqual(self.bot.bets.due(dt.datetime.now(UTC)), [])

        late = _interaction(self.bot, OTHER)
        run(bet_command.callback(late, "x"))
        self.assertIn("locked", late.response.sent[0][0])
        status = _interaction(self.bot, FRIEND)
        run(bet_status_command.callback(status))
        self.assertIn("(locked)", status.response.sent[0][0])
        self.assertIn("/bet-close", status.response.sent[0][0])
        blocked = _interaction(self.bot, OWNER)
        run(bet_create_command.callback(blocked, "Another", "x", "2h"))
        self.assertIn("waiting for its winner", blocked.response.sent[0][0])

        nope = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(nope, "<@3>"))
        self.assertIn("<@3> didn't join", nope.response.sent[0][0])
        self.assertIsNotNone(self.bot.bets.get(GUILD))

        close = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(close, "<@2>"))
        text, kwargs = self.bot.channel.sent[-1]
        self.assertTrue(text.startswith("**Bet closed: Next 5-star?**\n\N{TROPHY} Winner: <@2>\nWinning answer: Castorice"))
        self.assertIn("posted when the bet locked", text)
        self.assertEqual([u.id for u in kwargs["allowed_mentions"].users], [FRIEND])
        self.assertFalse(kwargs["allowed_mentions"].everyone)
        self.assertIn("Closed **Next 5-star?**", close.followup.sent[-1][0])
        self.assertTrue(close.followup.sent[-1][1]["ephemeral"])
        self.assertIsNone(self.bot.bets.get(GUILD))

    def test_close_open_bet_locks_it_and_lists_all(self):
        self.bot.bets.create(GUILD, CHANNEL, OWNER, "t", "d", NOW + dt.timedelta(days=30), NOW)
        for uid, answer in ((FRIEND, "a"), (OTHER, "b"), (OUTSIDER, "c")):
            self.bot.bets.answer(GUILD, uid, answer, NOW)
        friend = _interaction(self.bot, FRIEND)
        run(bet_close_command.callback(friend, "<@2>"))
        self.assertIn("Only the bot's owner", friend.response.sent[0][0])
        close = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(close, "<@2> and <@!4> <@2>"))
        text, kwargs = self.bot.channel.sent[-1]
        self.assertIn("Winners: <@2>, <@4>", text)
        self.assertIn("All answers (3):\n<@2>: a\n<@3>: b\n<@4>: c", text)
        self.assertEqual({u.id for u in kwargs["allowed_mentions"].users}, {FRIEND, OUTSIDER})
        self.assertIn("locked them first", close.followup.sent[-1][0])
        self.assertIsNone(self.bot.bets.get(GUILD))

    def test_close_needs_mentions(self):
        self.bot.bets.create(GUILD, CHANNEL, OWNER, "t", "d", NOW + dt.timedelta(days=30), NOW)
        self.bot.bets.answer(GUILD, FRIEND, "a", NOW)
        close = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(close, "Friend"))
        self.assertEqual(close.response.sent[0][0], "Mention the winners with @, e.g. `/bet-close winners:@name @name`")
        self.assertIsNotNone(self.bot.bets.get(GUILD))
        self.assertEqual(self.bot.channel.sent, [])

    def test_close_many_winners_pings_each_once(self):
        ids = [10 ** 17 + i for i in range(150)]
        self.bot.bets.create(GUILD, CHANNEL, OWNER, "t", "d", NOW + dt.timedelta(days=30), NOW)
        for uid in ids:
            self.bot.bets.answer(GUILD, uid, "x" * 50, NOW)
        close = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(close, " ".join(f"<@{u}>" for u in ids)))
        sent = self.bot.channel.sent
        self.assertGreater(len(sent), 2)
        self.assertTrue(all(len(text) <= 2000 for text, _ in sent))
        pinged = [u.id for _, kw in sent for u in kw["allowed_mentions"].users or []]
        self.assertEqual(pinged, ids)  # every winner once, in order
        self.assertLessEqual(len(close.followup.sent[-1][0]), 2000)
        self.assertIsNone(self.bot.bets.get(GUILD))

    def test_close_without_bet(self):
        close = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(close, "<@2>"))
        self.assertIn("no bet", close.response.sent[0][0])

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
