"""Bets: closing-time parsing, several bets per server, saving, the closing post and the server ping, without Discord."""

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
from bot.main import (AccessGroup, any_bet_autocomplete, bet_cancel_command, bet_close_command, bet_command,
                      bet_create_command, bet_info_command, lock_bet, open_bet_autocomplete)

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

    def _create(self, guild=GUILD, hours=2, title="Next 5-star?"):
        return self.store.create(guild, CHANNEL, OWNER, title, "Guess it", NOW + dt.timedelta(hours=hours), NOW)

    def test_several_bets_unique_titles(self):
        self._create()
        self._create(title="Next banner", hours=5)
        with self.assertRaisesRegex(BetError, "already a bet called \\*\\*Next 5-star\\?\\*\\*"):
            self._create(title="  next   5-STAR? ")
        self._create(guild=GUILD + 1)  # another server is fine
        self.assertEqual([b.title for b in self.store.all(GUILD)], ["Next 5-star?", "Next banner"])
        self.assertEqual(self.store.get(GUILD, "NEXT BANNER").title, "Next banner")
        self.assertEqual([b.title for b in self.store.suggest(GUILD, "banner", NOW)], ["Next banner"])
        self.assertEqual(len(self.store.suggest(GUILD, "", NOW)), 2)
        self.store.remove(GUILD, "next 5-star?")
        self.assertEqual([b.title for b in self.store.all(GUILD)], ["Next banner"])
        self._create()  # the title is free again
        with self.assertRaisesRegex(BetError, "title"):
            self._create(title="   ")

    def test_answers_and_changes(self):
        self._create()
        self._create(title="Other")
        bet, previous = self.store.answer(GUILD, "next 5-star?", FRIEND, "  Acheron  ", NOW)
        self.assertIsNone(previous)
        self.assertEqual(bet.title, "Next 5-star?")
        self.assertEqual(self.store.answer(GUILD, "Next 5-star?", FRIEND, "Castorice", NOW)[1], "Acheron")
        self.assertEqual(self.store.get(GUILD, "Next 5-star?").answers, {str(FRIEND): "Castorice"})
        self.assertEqual(self.store.get(GUILD, "Other").answers, {})  # each bet has its own answers
        with self.assertRaisesRegex(BetError, "can't join"):
            self.store.answer(GUILD, "Other", OWNER, "x", NOW)
        with self.assertRaisesRegex(BetError, "can't join"):
            self.store.answer(GUILD, "Other", OTHER, "x", NOW, is_owner=True)
        with self.assertRaisesRegex(BetError, "under 200"):
            self.store.answer(GUILD, "Other", OTHER, "x" * 201, NOW)
        with self.assertRaisesRegex(BetError, "locked"):
            self.store.answer(GUILD, "Other", OTHER, "x", NOW + dt.timedelta(hours=3))
        with self.assertRaisesRegex(BetError, 'No open bet called "Nope". Use `/bet-info`'):
            self.store.answer(GUILD, "Nope", OTHER, "x", NOW)
        with self.assertRaisesRegex(BetError, "No open bet"):
            self.store.answer(GUILD + 1, "Other", OTHER, "x", NOW)

    def test_saved_across_restarts_and_due(self):
        self._create()
        self._create(title="Later", hours=10)
        self.store.answer(GUILD, "Next 5-star?", FRIEND, "Acheron", NOW)
        again = BetStore(self.path)
        self.assertEqual(again.get(GUILD, "Next 5-star?").answers, {str(FRIEND): "Acheron"})
        self.assertEqual(again.due(NOW), [])
        self.assertEqual(again.due(NOW + dt.timedelta(hours=2)), [(GUILD, "Next 5-star?")])
        self.assertEqual(len(again.due(NOW + dt.timedelta(hours=11))), 2)
        self.assertEqual(len(json.loads(self.path.read_text())[str(GUILD)]), 2)

    def test_lock_keeps_bet(self):
        self._create()
        self._create(title="Other")
        self.store.answer(GUILD, "Next 5-star?", FRIEND, "Acheron", NOW)
        self.store.lock(GUILD, "Next 5-star?", posted=True)
        again = BetStore(self.path)
        bet = again.get(GUILD, "Next 5-star?")
        self.assertTrue(bet.locked and bet.posted)
        self.assertFalse(bet.is_open(NOW))  # locked even before the closing time
        self.assertTrue(again.get(GUILD, "Other").is_open(NOW))  # the other bet runs on
        self.assertEqual(again.due(NOW + dt.timedelta(hours=3)), [(GUILD, "Other")])  # already locked, not due again
        self.assertEqual([b.title for b in again.suggest(GUILD, "", NOW, open_only=True)], ["Other"])
        with self.assertRaisesRegex(BetError, "answers for .* are locked"):
            again.answer(GUILD, "Next 5-star?", OTHER, "x", NOW)
        with self.assertRaisesRegex(BetError, "waiting for its winners"):
            self._create()

    def test_old_single_bet_file(self):
        self.path.write_text(json.dumps({str(GUILD): {"title": "t", "description": "", "closes": 1, "channel": 2,
                                                      "creator": 3, "created": 0, "answers": {"5": "a"}}}))
        store = BetStore(self.path)
        bet = store.get(GUILD, "T")
        self.assertFalse(bet.locked or bet.posted)
        self.assertEqual(bet.answers, {"5": "a"})
        store.lock(GUILD, "t")
        self.assertIsInstance(json.loads(self.path.read_text())[str(GUILD)], list)  # saved in the new shape

    def test_long_old_title_found_by_its_first_100_characters(self):
        long = "x" * 150
        self.path.write_text(json.dumps({str(GUILD): [{"title": long, "description": "", "closes": 1, "channel": 2,
                                                       "creator": 3, "created": 0}]}))
        self.assertEqual(BetStore(self.path).get(GUILD, long[:100]).title, long)

    def test_broken_file_kept(self):
        self.path.write_text("{nope")
        with self.assertLogs("hoyo-bot", "ERROR"):
            self.assertEqual(BetStore(self.path).all(GUILD), [])
        self.assertTrue(self.path.with_suffix(".broken.json").exists())


class MessageTest(unittest.TestCase):
    def _bet(self, answers):
        return bets.Bet("Title", "Desc", 1800000000, CHANNEL, OWNER, 1700000000, answers)

    def test_announcement(self):
        bet = self._bet({})
        self.assertIn("<t:1800000000:F> (<t:1800000000:R>)", bets.announcement(bet))
        embed = bets.announcement_embed(bet, "Owner")
        self.assertEqual(embed.fields[1].name, "How bets work")
        text = embed.fields[1].value
        self.assertIn("`/bet title:Title answer:<your answer>`", text)
        self.assertIn("again", text)
        self.assertIn("`/bet-info title:Title`", text)
        self.assertIn("<t:1800000000:R>", text)
        self.assertNotIn("one bet", embed.footer.text.lower())

    def test_info_list(self):
        now = dt.datetime.fromtimestamp(1750000000, UTC)
        self.assertEqual(bets.info_list([], now), ["There are no bets in this server right now."])
        locked = self._bet({str(FRIEND): "a"})
        locked.title, locked.locked = "Locked one", True
        text = "\n".join(bets.info_list([self._bet({}), locked], now))
        self.assertIn("**2 bets in this server**", text)
        self.assertIn("**Title**: Desc\n-# answers lock <t:1800000000:R> \N{MIDDLE DOT} 0 joined", text)
        self.assertIn("**Locked one**: Desc\n-# locked, waiting for `/bet-close` \N{MIDDLE DOT} 1 joined", text)
        many = [bets.Bet(f"Bet {i}", "d" * 2000, 1800000000, CHANNEL, OWNER, 0) for i in range(30)]
        chunks = bets.info_list(many, now)
        self.assertTrue(all(len(c) <= 2000 for c in chunks))
        self.assertEqual("\n".join(chunks).count("**Bet "), 30)

    def test_info_detail(self):
        now = dt.datetime.fromtimestamp(1750000000, UTC)
        bet = self._bet({str(FRIEND): "Acheron", str(OTHER): "Castorice"})
        text = "\n".join(bets.info_detail(bet, now, FRIEND, made_it=False))
        self.assertTrue(text.startswith("**Title**\nDesc\nAnswers lock <t:1800000000:F>"))
        self.assertIn("Your answer: Acheron (change it with `/bet title:Title answer:...`)", text)
        self.assertIn("**Answers (2):**\n<@2>: Acheron\n<@3>: Castorice", text)
        self.assertIn("You haven't joined yet", "\n".join(bets.info_detail(bet, now, OUTSIDER, made_it=False)))
        self.assertIn("You made this bet", "\n".join(bets.info_detail(bet, now, OWNER, made_it=True)))
        bet.locked = True
        text = "\n".join(bets.info_detail(bet, now, OUTSIDER, made_it=False))
        self.assertIn("**Title** (locked)", text)
        self.assertIn("You didn't join this one.", text)
        self.assertIn("Nobody has joined yet.", "\n".join(bets.info_detail(self._bet({}), now, FRIEND, False)))
        big = self._bet({str(10 ** 17 + i): "x" * 200 for i in range(40)})
        chunks = bets.info_detail(big, now, FRIEND, False)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(c) <= 2000 for c in chunks))
        self.assertEqual("\n".join(chunks).count("<@"), 40)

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

    def is_done(self):
        return bool(self.sent) or self.deferred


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


def _interaction(bot, user_id, bot_in_server=True):
    return SimpleNamespace(client=bot, user=SimpleNamespace(id=user_id, display_name="Someone"), guild_id=GUILD,
                           channel_id=CHANNEL, response=_Response(), followup=_Followup(),
                           is_guild_integration=lambda: bot_in_server)


def _public(inter):
    """The messages an interaction sent that everyone sees: its response and its followups that aren't ephemeral."""
    return [(c, kw) for c, kw in inter.response.sent + inter.followup.sent if not kw.get("ephemeral")]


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
        T = "Next 5-star?"
        owner = _interaction(self.bot, OWNER)
        run(bet_create_command.callback(owner, T, "Guess the next one", "1d 12h"))
        content, kwargs = self.bot.channel.sent[-1]
        self.assertTrue(content.startswith("<@2> <@3>\n**New bet!** You have until <t:"))
        self.assertEqual(kwargs["embed"].fields[1].name, "How bets work")
        self.assertIn(f"/bet title:{T} answer:", kwargs["embed"].fields[1].value)
        self.assertIn("Tagged 2 people", owner.followup.sent[-1][0])
        bet = self.bot.bets.get(GUILD, T)
        self.assertEqual(bet.channel, CHANNEL)

        again = _interaction(self.bot, OWNER)
        run(bet_create_command.callback(again, "next 5-STAR?", "x", "2h"))
        self.assertIn("already a bet called", again.response.sent[0][0])
        second = _interaction(self.bot, OWNER)
        run(bet_create_command.callback(second, "Next banner", "Which one", "2d"))
        self.assertIn("Bet posted", second.followup.sent[-1][0])
        self.assertEqual(len(self.bot.bets.all(GUILD)), 2)

        friend = _interaction(self.bot, FRIEND)
        run(bet_command.callback(friend, "next 5-star?", "Acheron"))
        self.assertIn(f"Saved your answer for **{T}**", friend.response.sent[0][0])
        friend = _interaction(self.bot, FRIEND)
        run(bet_command.callback(friend, T, "Castorice"))
        self.assertIn('from "Acheron" to "Castorice"', friend.response.sent[0][0])
        other = _interaction(self.bot, OTHER)
        run(bet_command.callback(other, "Next banner", "Mydei"))
        self.assertEqual(self.bot.bets.get(GUILD, "Next banner").answers, {str(OTHER): "Mydei"})
        mine = _interaction(self.bot, OWNER)
        run(bet_command.callback(mine, T, "x"))
        self.assertIn("can't join", mine.response.sent[0][0])
        unknown = _interaction(self.bot, FRIEND)
        run(bet_command.callback(unknown, "Nope", "x"))
        self.assertEqual(unknown.response.sent[0][0], 'No open bet called "Nope". Use `/bet-info` to see the bets.')

        listing = _interaction(self.bot, FRIEND)
        run(bet_info_command.callback(listing, None))
        text, kw = listing.response.sent[0]
        self.assertTrue(kw["ephemeral"])
        self.assertIn(f"**{T}**: Guess the next one", text)
        self.assertIn("**Next banner**: Which one", text)
        self.assertIn("1 joined", text)
        info = _interaction(self.bot, OTHER)
        run(bet_info_command.callback(info, "NEXT 5-star?"))
        text, kw = info.response.sent[0]
        self.assertIn("Guess the next one", text)
        self.assertIn("<@2>: Castorice", text)  # everyone's answers are visible
        self.assertIn("You haven't joined yet", text)
        self.assertFalse(kw["allowed_mentions"].users)
        missing = _interaction(self.bot, OTHER)
        run(bet_info_command.callback(missing, "Nope"))
        self.assertIn('No bet called "Nope"', missing.response.sent[0][0])

        bet.closes = int(NOW.timestamp())  # make it due
        self.assertEqual(self.bot.bets.due(dt.datetime.now(UTC)), [(GUILD, T)])
        run(lock_bet(self.bot, GUILD, T))
        text, kwargs = self.bot.channel.sent[-1]
        self.assertIn(f"Answers locked: {T}", text)
        self.assertIn("<@2>: Castorice", text)
        self.assertIn("/bet-close", text)
        self.assertFalse(kwargs["allowed_mentions"].users)
        bet = self.bot.bets.get(GUILD, T)
        self.assertTrue(bet.locked and bet.posted)  # kept, waiting for the winner
        self.assertEqual(self.bot.bets.due(dt.datetime.now(UTC)), [])
        self.assertTrue(self.bot.bets.get(GUILD, "Next banner").is_open(dt.datetime.now(UTC)))

        late = _interaction(self.bot, OTHER)
        run(bet_command.callback(late, T, "x"))
        self.assertIn("locked", late.response.sent[0][0])
        info = _interaction(self.bot, FRIEND)
        run(bet_info_command.callback(info, T))
        self.assertIn("(locked)", info.response.sent[0][0])
        self.assertIn("/bet-close", info.response.sent[0][0])
        blocked = _interaction(self.bot, OWNER)
        run(bet_create_command.callback(blocked, T, "x", "2h"))
        self.assertIn("waiting for its winners", blocked.response.sent[0][0])

        nope = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(nope, T, "<@3>"))
        self.assertIn("<@3> didn't join", nope.response.sent[0][0])
        self.assertIsNotNone(self.bot.bets.get(GUILD, T))
        wrong = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(wrong, "Nope", "<@2>"))
        self.assertIn('No bet called "Nope"', wrong.response.sent[0][0])

        close = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(close, T.lower(), "<@2>"))
        text, kwargs = close.response.sent[0]
        self.assertFalse(kwargs.get("ephemeral"))
        self.assertTrue(text.startswith(f"**Bet closed: {T}**\n\N{TROPHY} Winner: <@2>\nWinning answer: Castorice"))
        self.assertIn("posted when the bet locked", text)
        self.assertEqual([u.id for u in kwargs["allowed_mentions"].users], [FRIEND])
        self.assertFalse(kwargs["allowed_mentions"].everyone)
        self.assertIn(f"Closed **{T}**", close.followup.sent[-1][0])
        self.assertTrue(close.followup.sent[-1][1]["ephemeral"])
        self.assertIsNone(self.bot.bets.get(GUILD, T))
        self.assertEqual([b.title for b in self.bot.bets.all(GUILD)], ["Next banner"])  # the other bet stays

    def test_autocomplete(self):
        for title, hours in (("Next 5-star?", 2), ("Next banner", 5), ("Weekly boss", 5)):
            self.bot.bets.create(GUILD, CHANNEL, OWNER, title, "d", dt.datetime.now(UTC) + dt.timedelta(hours=hours),
                                 dt.datetime.now(UTC))
        self.bot.bets.lock(GUILD, "Next 5-star?")
        inter = _interaction(self.bot, FRIEND)
        self.assertEqual([c.value for c in run(open_bet_autocomplete(inter, "next"))], ["Next banner"])
        choices = run(any_bet_autocomplete(inter, "NEXT"))
        self.assertEqual([c.value for c in choices], ["Next 5-star?", "Next banner"])
        self.assertEqual(choices[0].name, "Next 5-star? (locked)")
        self.assertEqual(len(run(any_bet_autocomplete(inter, ""))), 3)

    def test_close_open_bet_locks_it_and_lists_all(self):
        self.bot.bets.create(GUILD, CHANNEL, OWNER, "t", "d", dt.datetime.now(UTC) + dt.timedelta(days=30), dt.datetime.now(UTC))
        for uid, answer in ((FRIEND, "a"), (OTHER, "b"), (OUTSIDER, "c")):
            self.bot.bets.answer(GUILD, "t", uid, answer, NOW)
        friend = _interaction(self.bot, FRIEND)
        run(bet_close_command.callback(friend, "t", "<@2>"))
        self.assertIn("Only the bot's owner", friend.response.sent[0][0])
        close = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(close, "T", "<@2> and <@!4> <@2>"))
        text, kwargs = close.response.sent[0]
        self.assertIn("Winners: <@2>, <@4>", text)
        self.assertIn("All answers (3):\n<@2>: a\n<@3>: b\n<@4>: c", text)
        self.assertEqual({u.id for u in kwargs["allowed_mentions"].users}, {FRIEND, OUTSIDER})
        self.assertIn("locked them first", close.followup.sent[-1][0])
        self.assertIsNone(self.bot.bets.get(GUILD, "t"))

    def test_close_needs_mentions(self):
        self.bot.bets.create(GUILD, CHANNEL, OWNER, "t", "d", dt.datetime.now(UTC) + dt.timedelta(days=30), dt.datetime.now(UTC))
        self.bot.bets.answer(GUILD, "t", FRIEND, "a", NOW)
        close = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(close, "t", "Friend"))
        self.assertEqual(close.response.sent[0][0], "Mention the winners with @, e.g. `/bet-close title:t winners:@name @name`")
        self.assertIsNotNone(self.bot.bets.get(GUILD, "t"))
        self.assertEqual(_public(close), [])

    def test_close_many_winners_pings_each_once(self):
        ids = [10 ** 17 + i for i in range(150)]
        self.bot.bets.create(GUILD, CHANNEL, OWNER, "t", "d", dt.datetime.now(UTC) + dt.timedelta(days=30), dt.datetime.now(UTC))
        for uid in ids:
            self.bot.bets.answer(GUILD, "t", uid, "x" * 50, NOW)
        close = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(close, "t", " ".join(f"<@{u}>" for u in ids)))
        sent = _public(close)
        self.assertGreater(len(sent), 2)
        self.assertTrue(all(len(text) <= 2000 for text, _ in sent))
        pinged = [u.id for _, kw in sent for u in kw["allowed_mentions"].users or []]
        self.assertEqual(pinged, ids)  # every winner once, in order
        self.assertLessEqual(len(close.followup.sent[-1][0]), 2000)
        self.assertIsNone(self.bot.bets.get(GUILD, "t"))

    def test_close_without_bet(self):
        close = _interaction(self.bot, OWNER)
        run(bet_close_command.callback(close, "t", "<@2>"))
        self.assertIn("No bet called", close.response.sent[0][0])

    def test_only_owner_creates_and_cancels(self):
        friend = _interaction(self.bot, FRIEND)
        run(bet_create_command.callback(friend, "t", "d", "2h"))
        self.assertIn("Only the bot's owner", friend.response.sent[0][0])
        self.bot.bets.create(GUILD, CHANNEL, OWNER, "t", "d", dt.datetime.now(UTC) + dt.timedelta(days=30), dt.datetime.now(UTC))
        friend = _interaction(self.bot, FRIEND)
        run(bet_cancel_command.callback(friend, "t"))
        self.assertIsNotNone(self.bot.bets.get(GUILD, "t"))
        owner = _interaction(self.bot, OWNER)
        run(bet_cancel_command.callback(owner, "T"))
        self.assertIsNone(self.bot.bets.get(GUILD, "t"))
        self.assertIn("Bet cancelled", owner.response.sent[0][0])
        self.assertFalse(owner.response.sent[0][1].get("ephemeral"))

    def test_bot_not_in_server(self):
        """Through the owner's own account (User Install) in a server without the bot: everyone with access is tagged,
        everything is posted as the command's reply, and the lock only locks."""
        T = "Next 5-star?"
        owner = _interaction(self.bot, OWNER, bot_in_server=False)
        run(bet_create_command.callback(owner, T, "Guess the next one", "1d"))
        self.assertEqual(self.bot.channel.sent, [])  # nothing sent through the channel
        self.assertEqual(self.bot.guild.asked, [])  # membership isn't checked
        content, kwargs = owner.response.sent[0]
        self.assertFalse(kwargs.get("ephemeral"))
        self.assertTrue(content.startswith("<@2> <@3> <@4>\n**New bet!**"))  # the outsider too, not the owner
        self.assertNotIn("<@1>", content)
        self.assertTrue(kwargs["allowed_mentions"].users)
        self.assertFalse(kwargs["allowed_mentions"].everyone)
        self.assertIn("shows everyone's answers", kwargs["embed"].fields[1].value)
        note, note_kw = owner.followup.sent[-1]
        self.assertTrue(note_kw["ephemeral"])
        self.assertIn("not a member of this server", note)
        self.assertIn("everyone with access (3 people)", note)
        self.assertIn("/bet-close", note)
        bet = self.bot.bets.get(GUILD, T)
        self.assertFalse(bet.member)
        self.assertFalse(BetStore(Path(self.dir.name) / "bets.json").get(GUILD, T).member)  # saved

        friend = _interaction(self.bot, FRIEND, bot_in_server=False)
        run(bet_command.callback(friend, T, "Acheron"))
        self.assertIn("Saved your answer", friend.response.sent[0][0])
        info = _interaction(self.bot, OTHER, bot_in_server=False)
        run(bet_info_command.callback(info, T))
        self.assertIn("<@2>: Acheron", info.response.sent[0][0])

        bet.closes = int(NOW.timestamp())
        late = _interaction(self.bot, OTHER, bot_in_server=False)
        run(bet_command.callback(late, T, "x"))  # past the closing time, even before the loop locks it
        self.assertIn("locked", late.response.sent[0][0])
        run(lock_bet(self.bot, GUILD, T))
        self.assertEqual(self.bot.channel.sent, [])  # no post where the bot isn't
        bet = self.bot.bets.get(GUILD, T)
        self.assertTrue(bet.locked)
        self.assertFalse(bet.posted)

        close = _interaction(self.bot, OWNER, bot_in_server=False)
        run(bet_close_command.callback(close, T, "<@2>"))
        text, kwargs = close.response.sent[0]
        self.assertFalse(kwargs.get("ephemeral"))
        self.assertIn("All answers (1):\n<@2>: Acheron", text)
        self.assertEqual([u.id for u in kwargs["allowed_mentions"].users], [FRIEND])
        self.assertTrue(close.followup.sent[-1][1]["ephemeral"])
        self.assertIsNone(self.bot.bets.get(GUILD, T))
        self.assertEqual(self.bot.channel.sent, [])

        run(bet_create_command.callback(_interaction(self.bot, OWNER, bot_in_server=False), "t", "d", "2h"))
        cancel = _interaction(self.bot, OWNER, bot_in_server=False)
        run(bet_cancel_command.callback(cancel, "t"))
        self.assertIn("Bet cancelled: t", cancel.response.sent[0][0])
        self.assertFalse(cancel.response.sent[0][1].get("ephemeral"))
        self.assertIsNone(self.bot.bets.get(GUILD, "t"))
        self.assertEqual(self.bot.channel.sent, [])

    def test_old_bets_file_counts_as_member(self):
        path = Path(self.dir.name) / "old.json"
        path.write_text(json.dumps({str(GUILD): [{"title": "t", "description": "d", "closes": 1, "channel": CHANNEL,
                                                  "creator": OWNER, "created": 0}]}), encoding="utf-8")
        self.assertTrue(BetStore(path).get(GUILD, "t").member)

    def test_ping_server_without_bot_suggests_access_ping(self):
        async def gone(gid):
            raise discord.Forbidden(SimpleNamespace(status=403, reason="Forbidden"), "Missing Access")
        self.bot.fetch_guild = gone
        inter = _interaction(self.bot, OWNER, bot_in_server=False)
        run(AccessGroup().ping_server.callback(AccessGroup(), inter, "hello"))
        self.assertIn("/access ping", inter.followup.sent[-1][0])

    def test_past_time_refused(self):
        owner = _interaction(self.bot, OWNER)
        run(bet_create_command.callback(owner, "t", "d", "2020-01-01 10:00"))
        self.assertIn("past", owner.response.sent[0][0])
        self.assertIsNone(self.bot.bets.get(GUILD, "t"))


if __name__ == "__main__":
    unittest.main()
