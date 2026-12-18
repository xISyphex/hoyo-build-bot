"""Discord entry point: /genshin, /hsr and /zzz lookups plus the /<game>-claim commands."""

from __future__ import annotations

import asyncio
import dataclasses
import datetime as dt
import io
import logging
import math
import os
import random
import re
import time

import aiohttp
import discord
import genshin
from discord import app_commands
from discord.ext import tasks

from . import bets, borrow, matching, news, patch, optimize, records, scold, timezones, web
from .access import PRIVATE, AccessList
from .assets import Assets
from .claims import ClaimStore
from .card import CardMaker, server_name
from .embeds import build_embed
from .effective import EffectiveStats
from .enka import ERRORS, EnkaClient, EnkaError
from .games import is_unnamed
from .guide import ART, OpenGuideButton, PageButton, guide_message, open_guide_view
from .hoyolab import HoyolabClient, HoyolabError
from .hoyolab_links import LinkStore, cookie_string, games_of, load_key
from .models import CharacterBuild, PlayerProfile
from .ratelimit import LookupLimit
from .set_emojis import SetEmojis
from .unreleased import Unreleased
from .hsr_enemies import HsrEnemies
from .zzz_enemies import ZzzEnemies
from .stats import add_enka
from .unit_traits import UnitTraits

log = logging.getLogger("hoyo-bot")

USER_AGENT = os.environ.get("ENKA_USER_AGENT", "HoyoBuildBot/1.0 (Discord bot)")
UID_RE = re.compile(r"^\d{8,10}$")
GAME_NAMES = {"genshin": "Genshin Impact", "hsr": "Honkai: Star Rail", "zzz": "Zenless Zone Zero"}
PROFILE_URLS = {"genshin": "https://enka.network/u/{uid}/", "hsr": "https://enka.network/hsr/{uid}/",
                "zzz": "https://enka.network/zzz/{uid}/"}


class PrivateTree(app_commands.CommandTree):
    """Lets only the owner and the users on the access list run commands."""

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if self.client.access.allowed(interaction.user.id):
            return True
        # People the owner enabled with /scold-enable may run /scold even without access to the rest of the bot.
        store = getattr(self.client, "scold", None)
        if (getattr(interaction, "data", None) or {}).get("name") == "scold" and store and store.text(interaction.user.id) is not None:
            return True
        if interaction.type == discord.InteractionType.application_command:
            await interaction.response.send_message(PRIVATE, ephemeral=True)
        return False  # autocomplete just shows no suggestions


class HoyoBot(discord.Client):
    def __init__(self) -> None:
        super().__init__(intents=discord.Intents.none())
        # Commands work wherever the bot is in the server, and also for people who added it
        # to their own account ("User Install"): in any server, DMs and group chats.
        self.tree = PrivateTree(
            self,
            allowed_installs=app_commands.AppInstallationType(guild=True, user=True),
            allowed_contexts=app_commands.AppCommandContext(guild=True, dm_channel=True, private_channel=True),
        )
        cache_dir = os.environ.get("CACHE_DIR", "data")
        self.assets = Assets(cache_dir)
        # Lives next to the game data, which the VM setup script and the Docker volume keep across updates.
        self.claims = ClaimStore(os.environ.get("CLAIMS_FILE", os.path.join(cache_dir, "claims.json")))
        self.timezones = timezones.TimezoneStore(os.environ.get("TIMEZONES_FILE", os.path.join(cache_dir, "timezones.json")))
        self.scold = scold.ScoldStore(os.environ.get("SCOLD_FILE", os.path.join(cache_dir, "scold.json")))
        self.access = AccessList(os.environ.get("ACCESS_FILE", os.path.join(cache_dir, "access.json")))
        self.bets = bets.BetStore(os.environ.get("BETS_FILE", os.path.join(cache_dir, "bets.json")))  # /bet-create
        # New lookups per person per hour (the owner has no limit); the dropdown and buttons don't count.
        self.lookups = LookupLimit(int(os.environ.get("LOOKUPS_PER_HOUR", "15")))
        self.session: aiohttp.ClientSession | None = None
        self.enka: EnkaClient | None = None
        # Characters off the showcase, from HoYoLAB; only when the server has a HoYoLAB login (cookies).
        # People's own HoYoLAB logins (/hoyolab link) unlock their own UIDs; HOYOLAB_COOKIES is the server's own.
        # Their cookies are encrypted with a key kept outside the data folder (or given as HOYOLAB_LINKS_KEY).
        key = load_key(os.environ.get("HOYOLAB_KEY_FILE", ".hoyolab.key"), os.environ.get("HOYOLAB_LINKS_KEY"))
        self.links = LinkStore(os.environ.get("HOYOLAB_LINKS_FILE", os.path.join(cache_dir, "hoyolab_links.json")), key)
        cookies = os.environ.get("HOYOLAB_COOKIES", "").strip()
        # Which substats each character wants, for the effective substat count on the card.
        self.effective = EffectiveStats(cache_dir)
        self.unreleased = Unreleased(cache_dir)  # the beta's new characters, for trying gear on them
        self.assets.extras.append(self.unreleased.apply)
        self.zzz_enemies = ZzzEnemies(cache_dir)  # each battle's boss, level and HP for /zzz-sd, /zzz-da
        self.hsr_enemies = HsrEnemies(cache_dir)  # each node's enemies, level and HP for /hsr-moc, /hsr-pf, /hsr-apoc, /hsr-aa
        self.hoyolab = HoyolabClient(cookies or None, self.assets, self.links, self.effective)
        # Element and path symbols for the patch card's banners, newer units included.
        self.traits = UnitTraits(cache_dir)
        self.hoyolab.traits = self.traits
        # Where each server wants new videos from the official YouTube channels (/<game>-news).
        self.news = news.NewsStore(os.path.join(cache_dir, "news.json"))
        self._banner_refresh = -3600.0  # when a new character on a banner last made the game data download again
        self.set_emojis: SetEmojis | None = None
        self.cards: CardMaker | None = None
        # The optimizer website (bot/web), only when WEB_BASE_URL is set; /hsr-optimize then answers with a link to it.
        try:
            self.web_config = web.config_from_env()
        except ValueError as exc:
            log.error("The optimizer site is off: %s", exc)
            self.web_config = None
        self.web: web.WebContext | None = None
        self._web_runner = None

    async def setup_hook(self) -> None:
        self.session = aiohttp.ClientSession(headers={"User-Agent": USER_AGENT}, trust_env=True)
        self.enka = EnkaClient(self.session, self.assets)
        self.set_emojis = SetEmojis(self, self.session)
        self.cards = CardMaker(self.session, self.assets.cache_dir, self.effective)
        if self.assets.is_stale():
            log.info("Downloading game data from Enka.Network")
            await self.assets.refresh(self.session)
        else:
            self.assets.load()
        self.refresh_assets.start()
        self.warm_calendars.start()
        self.check_news.start()
        self.lock_bets.start()
        if self.web_config:
            context = web.WebContext(self.assets, self.effective, self.unreleased, web.SessionStore(), self.web_config.base_url)
            try:
                self._web_runner = await web.start(context, self.web_config)
                self.web = context
            except OSError:
                log.exception("Could not start the optimizer site; /hsr-optimize answers in Discord instead")

        # The bot's owner (or its team on the Developer Portal) always has access and manages the list.
        app = await self.application_info()
        self.access.owners = {m.id for m in app.team.members} if app.team else {app.owner.id}

        for game in GAME_NAMES:
            self.tree.add_command(make_command(game))
            self.tree.add_command(make_claim_command(game))
            if game in ("hsr", "zzz"):  # a command per mode: /hsr-moc, /hsr-pf, /hsr-apoc, /hsr-aa, /zzz-sd, /zzz-da
                for mode in records.MODES[game]:
                    self.tree.add_command(make_mode_command(game, mode))
            else:
                self.tree.add_command(make_records_command(game))
            self.tree.add_command(make_stats_command(game))
            self.tree.add_command(make_patch_command(game))
            self.tree.add_command(make_news_command(game))
        self.tree.add_command(make_optimize_command(web_on=self.web is not None))
        self.tree.add_command(AccessGroup())
        self.tree.add_command(HoyolabGroup())
        self.tree.add_command(help_command)
        self.tree.add_command(timezone_command)
        self.tree.add_command(pat_command)
        for command in (scold_enable_command, scold_disable_command, scold_list_command, hsr_mvp_command, scold_command):
            self.tree.add_command(command)
        for command in (bet_create_command, bet_command, bet_close_command, bet_cancel_command, bet_info_command):
            self.tree.add_command(command)
        self.add_dynamic_items(PageButton, OpenGuideButton)  # the guide's buttons, also on old messages
        guild_id = os.environ.get("DEV_GUILD_ID")
        if guild_id:
            # Guild commands appear instantly; global ones can take up to an hour.
            guild = discord.Object(id=int(guild_id))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()

    @tasks.loop(hours=12)
    async def refresh_assets(self) -> None:
        if self.assets.is_stale():
            await self.assets.refresh(self.session)
        await self.unreleased.refresh(self.session, self.assets)
        if self.effective.is_stale():
            await self.effective.refresh(self.session)
            await self.hoyolab.learn_own()
        if self.traits.is_stale():
            await self.traits.refresh(self.session)

    @tasks.loop(minutes=30)
    async def warm_calendars(self) -> None:
        """The patch commands' calendars, read ahead so the commands answer at once. A character on a running banner
        that the game data doesn't know yet (a new release) makes the bot download the game data again, at most once
        an hour, so the new character can be looked up without waiting for the twice-daily refresh."""
        await self.hoyolab.warm_calendars(GAME_NAMES)
        missing = {game: patch.unknown_characters(info, self.assets.character_names(game))
                   for game in GAME_NAMES if (info := self.hoyolab.cached_patch(game))}
        missing = {game: names for game, names in missing.items() if names}
        if missing and time.monotonic() - self._banner_refresh > 3600:
            self._banner_refresh = time.monotonic()
            log.info("New characters on the banners, reading the game data again: %s", missing)
            await self.assets.refresh(self.session)

    @tasks.loop(minutes=10)
    async def check_news(self) -> None:
        """Posts new videos from the official YouTube channels to the channels picked with /<game>-news."""
        for game, channel_id in news.CHANNELS.items():
            targets = self.news.targets(game)
            if not targets:
                continue
            try:
                async with self.session.get(news.FEED.format(channel_id)) as resp:
                    resp.raise_for_status()
                    videos = news.parse_feed(await resp.text())
            except Exception as exc:
                log.info("Couldn't read the %s YouTube feed: %s", game, exc)
                continue
            for _, title, url in self.news.new_videos(game, videos):
                log.info("New %s video: %s", game, title)
                for target in targets:
                    channel = self.get_channel(target)
                    try:
                        channel = channel or await self.fetch_channel(target)
                        await channel.send(news.message(GAME_NAMES[game], title, url))
                    except discord.HTTPException as exc:
                        log.warning("Couldn't post the %s video to channel %s: %s", game, target, exc)

    @tasks.loop(seconds=30)
    async def lock_bets(self) -> None:
        """Locks every bet, of every server, whose closing time has passed and posts its answers; the owner then names
        the winners with /bet-close. The first run comes right after start-up, so a bet that reached its time while the
        bot was off is locked then."""
        for guild_id, title in self.bets.due(dt.datetime.now(dt.timezone.utc)):
            try:
                await lock_bet(self, guild_id, title)
            except Exception:
                log.exception("Couldn't lock the bet %r in server %s", title, guild_id)

    @refresh_assets.before_loop
    @warm_calendars.before_loop
    @check_news.before_loop
    @lock_bets.before_loop
    async def _wait_ready(self) -> None:
        await self.wait_until_ready()

    async def close(self) -> None:
        if self._web_runner:
            await self._web_runner.cleanup()
        if self.session:
            await self.session.close()
        await super().close()


async def render(bot: HoyoBot, profile: PlayerProfile, build: CharacterBuild, donor: CharacterBuild | None = None) -> dict:
    """The build card image and its dropdown for one character, ready to send.

    With a donor, the character wears the donor's weapon and gear (a what-if), and so does every character picked
    from the dropdown. If the card can't be drawn, the reply falls back to the all-text embed.
    """
    view = CharacterView(profile, build, donor)
    shown = build
    if donor and donor.name != build.name:
        shown = borrow.borrow(bot.assets, build, donor)
    content = borrowed_line(shown)
    try:
        png = await bot.cards.render(profile, shown)
    except Exception:
        log.exception("Could not draw the build card for %s", shown.name)
    else:
        return {"content": content, "embed": None, "view": view, "file": discord.File(io.BytesIO(png), filename="build.png")}
    pieces = await bot.set_emojis.for_pieces(shown)
    return {"content": content, "embed": build_embed(profile, shown, piece_emojis=pieces), "view": view}


def borrowed_line(build: CharacterBuild) -> str | None:
    """The line above a what-if card, saying whose gear it is."""
    if not build.borrowed_from:
        if build.source == "beta":
            return (f"**{build.name}** isn't released yet. These are beta stats at max level with all traces and no gear.\n"
                    "-# Add `gear_from` to see them in another character's gear.")
        return None
    line = f"**{build.name}** wearing **{build.borrowed_from}**'s {borrow.GEAR_WORDS[build.game]}"
    if build.game == "genshin":  # the store has no numbers for weapon passives, so those can't be moved
        line += "\n-# Weapon passive stats (like Mistsplitter's DMG Bonus) aren't moved, only the weapon's own stats."
    elif build.source == "unowned":
        built = "max level, all traces, no eidolons" if build.game == "hsr" else "max level, core skill F, no mindscapes"
        line += f"\n-# {build.name} isn't on this account, so they are shown fully built: {built}."
    elif build.source != "beta":
        built = "Lv. 80 with every trace" if build.game == "hsr" else "Lv. 60 with the core skill at F"
        line += f"\n-# {build.name} is shown fully built: {built}."
    if build.source == "beta":
        line += f"\n-# {build.name} isn't released yet: beta stats at max level with all traces, which can still change."
    return line


def as_edit(reply: dict) -> dict:
    """The same reply for editing a message: the card replaces the old one (or is removed)."""
    reply = dict(reply)
    file = reply.pop("file", None)
    reply["attachments"] = [file] if file else []
    return reply


class CharacterSelect(discord.ui.Select):
    """Dropdown to flip between the other characters in the same showcase."""

    def __init__(self, profile: PlayerProfile, current: str, donor: CharacterBuild | None = None):
        shown = profile.characters[:25]
        if all(c.name != current for c in shown):  # Discord allows 25 options; keep the one on screen
            shown = [*shown[:24], *(c for c in profile.characters if c.name == current)]
        options = [
            discord.SelectOption(
                label=c.name[:100],
                description=f"Lv. {c.level}" + (" · from HoYoLAB" if c.source == "hoyolab" else ""),
                default=c.name == current,
            )
            for c in shown
        ]
        placeholder = f"Try {donor.name}'s gear on another character" if donor else "Show another character"
        super().__init__(placeholder=placeholder[:150], options=options)
        self.profile = profile
        self.donor = donor

    async def callback(self, interaction: discord.Interaction) -> None:
        build = next(c for c in self.profile.characters if c.name == self.values[0])
        # Drawing a new card can take longer than Discord's 3-second reply window.
        await interaction.response.defer()
        await interaction.edit_original_response(**as_edit(await render(interaction.client, self.profile, build, self.donor)))


class CharacterView(discord.ui.View):
    def __init__(self, profile: PlayerProfile, build: CharacterBuild, donor: CharacterBuild | None = None):
        super().__init__(timeout=600)
        if len(profile.characters) > 1:
            self.add_item(CharacterSelect(profile, build.name, donor))
        self.add_item(discord.ui.Button(label="Open on Enka.Network", url=profile.profile_url))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.client.access.allowed(interaction.user.id):
            return True
        await interaction.response.send_message(PRIVATE, ephemeral=True)
        return False


def make_command(game: str) -> app_commands.Command:
    @app_commands.command(name=game, description=f"Show a {GAME_NAMES[game]} character's stats and build")
    @app_commands.describe(
        character="Character name (from the player's showcase)",
        gear_from=f"Another character whose {borrow.GEAR_WORDS[game]} the first one should wear, to see their stats",
        uid="In-game UID. Leave empty to use the one you claimed with /" + game + "-claim",
        server=SERVER_HELP,
    )
    @app_commands.choices(server=SERVER_CHOICES)
    async def command(interaction: discord.Interaction, character: str, gear_from: str | None = None,
                      uid: str | None = None, server: str | None = None) -> None:
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        uid = resolve_uid(bot.claims, interaction.user.id, game, uid, bot.links, server)
        if uid is None:
            await interaction.response.send_message(no_uid_message(bot, interaction.user.id, game, server), ephemeral=True)
            return
        if not UID_RE.match(uid):
            await interaction.response.send_message("A UID is 8 to 10 digits, like `618285856`.", ephemeral=True)
            return
        if not bot.access.is_owner(interaction.user.id):
            next_free = bot.lookups.take(interaction.user.id)
            if next_free is not None:
                await interaction.response.send_message(
                    f"You've used your {bot.lookups.per_hour} lookups for this hour. "
                    f"You can look up again <t:{math.ceil(next_free)}:R>.",
                    ephemeral=True,
                )
                return
        await interaction.response.defer(thinking=True)
        profile, problem, hoyolab_problem = None, None, None
        hoyolab = bot.hoyolab.available(game, uid)
        # The player linked this UID with /hoyolab link: their own HoYoLAB data comes first (read alongside Enka),
        # and the showcase is the fallback. Anyone else's UID reads the showcase first, as before.
        linked = bot.hoyolab.linked(game, uid)
        first = asyncio.ensure_future(bot.hoyolab.fetch(game, uid)) if linked else None
        profile, saved_note, problem = await showcase(bot, game, uid)
        # A UID that doesn't exist stays an error; with Enka down (and no recent showcase), HoYoLAB can still help.
        if problem and not linked and (not hoyolab or problem in (ERRORS[400], ERRORS[404])):
            await interaction.followup.send("Something went wrong reading that profile. Try again later."
                                            if problem == ENKA_FAILED else problem)
            return
        if profile is None:
            profile = PlayerProfile(game, uid, f"UID {uid}", 0, [], 60, PROFILE_URLS[game].format(uid=uid))
        if first is not None:
            try:
                profile = hoyolab_first(profile, await first)
            except HoyolabError as exc:
                hoyolab_problem = str(exc)
        elif hoyolab and (known := bot.hoyolab.cached(game, uid)):
            profile = with_hoyolab(profile, known)

        match = pick(bot, game, profile, character)
        beta = None
        if not match:  # a character from the next version's beta: shown bare, or in gear_from's gear
            beta = bot.unreleased.build(bot.assets, game, matching.find(character, bot.assets.character_names(game)) or "")
        if not match and not beta and hoyolab and first is None and bot.hoyolab.cached(game, uid) is None:
            # Not on the showcase: HoYoLAB has every character, if the player's Battle Chronicle is public.
            try:
                profile = with_hoyolab(profile, await bot.hoyolab.fetch(game, uid))
            except HoyolabError as exc:
                hoyolab_problem = str(exc)
            match = pick(bot, game, profile, character)
        if not match and not beta and gear_from:
            # A character they don't own can still try gear on: fully built, with no eidolons.
            beta = await bot.unreleased.unowned(bot.session, bot.assets, game,
                                                matching.find(character, bot.assets.character_names(game)) or "")
        if not match and not beta:
            extra = f"\n{hoyolab_problem}" if hoyolab_problem else ""
            if problem:
                await interaction.followup.send(problem + extra)
            elif not profile.characters:
                hint = (
                    "Their in-game character showcase is empty or has **Show Character Details** turned off. "
                    "They can turn it on in their in-game profile, then try again in a few minutes."
                )
                await interaction.followup.send(f"**{profile.nickname}** (UID {uid}) has no characters to show. {hint}{extra}")
            else:
                names = [c.name for c in profile.characters]
                where = "characters" if hoyolab and hoyolab_problem is None else "showcase"
                await interaction.followup.send(
                    f"**{character}** isn't in {profile.nickname}'s {where}. "
                    f"Characters shown: {', '.join(names[:40])}{' and more' if len(names) > 40 else ''}.\n"
                    + ("Only the characters on the in-game profile showcase can be looked up." if where == "showcase" else "")
                    + extra
                )
            return
        build = beta or next(c for c in profile.characters if c.name == match)
        donor = None
        if gear_from:
            donor_name = pick(bot, game, profile, gear_from)
            if not donor_name and hoyolab and first is None and bot.hoyolab.cached(game, uid) is None:
                # Not on the showcase: HoYoLAB has every character of a linked account.
                try:
                    profile = with_hoyolab(profile, await bot.hoyolab.fetch(game, uid))
                except HoyolabError as exc:
                    hoyolab_problem = str(exc)
                donor_name = pick(bot, game, profile, gear_from)
            donor = next((c for c in profile.characters if c.name == donor_name), None)
            problem = borrow_problem(game, profile, build, donor, gear_from)
            if problem:
                await interaction.followup.send(problem + (f"\n{hoyolab_problem}" if hoyolab_problem and donor is None else ""))
                return
        reply = await render(bot, profile, build, donor)
        if linked and hoyolab_problem and build.source != "hoyolab":  # e.g. the link expired: say why it's the showcase
            reply["content"] = "\n".join(filter(None, [reply.get("content"), f"-# {hoyolab_problem} Showing the "
                                                        "in-game showcase instead."]))
        if saved_note and build.source == "enka":
            reply["content"] = "\n".join(filter(None, [reply.get("content"), saved_note]))
        await interaction.followup.send(**reply)

    @command.autocomplete("character")
    @command.autocomplete("gear_from")
    async def character_autocomplete(interaction: discord.Interaction, current: str):
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        uid = resolve_uid(bot.claims, interaction.user.id, game, getattr(interaction.namespace, "uid", None), bot.links,
                          getattr(interaction.namespace, "server", None)) or ""
        names: list[str] = []
        if UID_RE.match(uid):
            # Only use a profile we already have; autocomplete must answer within 3 seconds.
            profile = bot.enka.cached(game, uid)
            if profile:
                names = [c.name for c in profile.characters]
                known = bot.hoyolab.cached(game, uid) if bot.hoyolab.available(game, uid) else None
                names += [b.name for b in known or []]
            else:
                # Warm the cache so the next keystroke can put their showcase first.
                task = asyncio.create_task(bot.enka.fetch(game, uid))
                task.add_done_callback(lambda t: t.cancelled() or t.exception())
        # Every character in the game is suggested; the player's own come first when nothing is typed yet.
        names = list(dict.fromkeys(names + bot.assets.character_names(game)))
        return [app_commands.Choice(name=n, value=n) for n in matching.suggest(current, names)]

    return command


def excluded_names(text: str | None, names: list[str]) -> tuple[list[str], list[str]]:
    """The characters named in an `exclude` option ("Acheron, kafka"), and the parts that match nobody."""
    found, unknown = [], []
    for part in (text or "").split(","):
        part = part.strip()
        if not part:
            continue
        match = matching.find(part, names)
        if not match:
            unknown.append(part)
        elif match not in found:
            found.append(match)
    return found, unknown


CONE_WORDS = {"DMG": "DMG", "CriticalDamageBase": "CRIT DMG", "CriticalChanceBase": "CRIT Rate", "AttackAddedRatio": "ATK",
              "HPAddedRatio": "HP", "DefenceAddedRatio": "DEF", "SpeedAddedRatio": "SPD", "DefIgnore": "DEF ignored",
              "BreakDamageAddedRatioBase": "Break Effect", "ElationDamageAddedRatioBase": "Elation",
              "Vulnerability": "DMG taken by enemies", "BreakDMG": "Break DMG", "BreakDefIgnore": "DEF ignored by Break DMG"}


# Under the Discord-only /hsr-optimize card, when the optimizer website is off (WEB_BASE_URL unset or the site failed).
WEB_OFF_NOTE = ("-# Quick estimate from the relics your characters wear. The full optimizer website (any team, light "
                "cone, traces, relic import) isn't switched on for this bot.")


def optimize_text(result: optimize.Result, target: CharacterBuild, relic_set: str, planar_set: str) -> str:
    """The lines above an optimized card: what was scored, the gain and whose relic each piece is."""
    name = result.build.name
    lines = [f"**{name}** in the best **{relic_set}** and **{planar_set}** pieces this account's characters wear"]
    if result.current:
        gain = (result.index / result.current - 1) * 100
        verdict = (f"{gain:+.1f}% against what {name} wears now" if abs(gain) >= 0.05
                   else f"the same as what {name} wears now")
        lines.append(f"Damage index: **{verdict}**")
    if result.build.weapon and result.cones > 1:
        whose = "their own" if result.cone_owner == name else f"from {result.cone_owner}"
        lines.append(f"Light cone: **{result.build.weapon.name}** ({whose}), the best of the {result.cones} of their "
                     "Path worn on this account")
    effect = {k: v for k, v in (result.cone_effect or {}).items() if "Break" not in k or "Break Effect" in result.counted}
    if result.build.weapon and effect:
        counted = ", ".join(f"+{value * 100:.3g}% {CONE_WORDS.get(key, key)}" for key, value in effect.items())
        lines.append(f"-# {result.build.weapon.name}'s effect is counted as {counted}.")
    if result.kit and (result.kit.buffs or result.kit.hit):
        buffs = {k: v for k, v in result.kit.buffs.items() if "Break" not in k or "Break Effect" in result.counted}
        parts = []
        if result.kit.hit:
            stat = {"atk": "ATK", "hp": "Max HP", "def": "DEF"}.get(result.kit.scaling or "", "")
            parts.append(f"strongest hit {result.kit.hit} ({result.kit.multiplier * 100:.0f}% of {stat})")
        if buffs:
            parts.append("own buffs " + ", ".join(f"+{v * 100:.3g}% {CONE_WORDS.get(k, k)}" for k, v in buffs.items()))
        lines.append(f"-# {name}'s abilities are counted as: {'; '.join(parts)}.")
    owners: dict[str, list[str]] = {}
    for piece in result.pieces:
        owners.setdefault(piece.owner, []).append(piece.gear.slot)
    lines.append(" · ".join(f"{', '.join(slots)} from {'their own' if owner == name else owner}"
                            for owner, slots in owners.items()))
    lines.append(f"-# Scored on {', '.join(result.counted)}. {result.tried:,} combinations tried. Set effects count at full "
                 "stacks, and so do light cone effects; team buffs and enemy debuffs don't. "
                 + ("Speed counts by Memory of Chaos breakpoints." if "SPD" in result.counted
                    else "Speed isn't counted (the `speed` option turns it on)."))
    if target.source == "unowned":
        lines.append(f"-# {name} isn't on this account, so they are scored fully built with no eidolons.")
    elif target.source != "beta":
        lines.append(f"-# {name} is scored fully built: Lv. 80 with every trace.")
    if target.source == "beta":
        lines.append(f"-# {name} isn't released yet: beta stats at max level with all traces, which can still change.")
    return "\n".join(lines)


NO_CHARACTERS = ("I can't see any of this account's characters. Link it with `/hoyolab link` so every character's relics "
                 "can be used, or put characters on the in-game showcase with **Show Character Details** on.")


async def hsr_characters(bot: HoyoBot, uid: str) -> tuple[PlayerProfile, list[CharacterBuild]]:
    """The account's Star Rail characters for /hsr-optimize: the showcase from Enka plus every character HoYoLAB has
    when the account is linked, read at the same time. Also returns HoYoLAB's own list (empty when it had none)."""
    game = "hsr"

    async def enka_profile():
        try:
            return await bot.enka.fetch(game, uid)
        except Exception as exc:
            log.info("No Enka profile for %s %s: %s", game, uid, exc)
            return None

    async def hoyolab_builds():
        if not bot.hoyolab.available(game, uid):
            return []
        try:
            return await bot.hoyolab.fetch(game, uid)
        except HoyolabError as exc:
            log.info("No HoYoLAB characters for %s %s: %s", game, uid, exc)
            return []

    profile, extra = await asyncio.gather(enka_profile(), hoyolab_builds())
    if profile is None:
        profile = PlayerProfile(game, uid, f"UID {uid}", 0, [], 60, PROFILE_URLS[game].format(uid=uid))
    return with_hoyolab(profile, extra), extra


def optimize_preselect(assets: Assets, characters: list[CharacterBuild], character: str | None, relic_set: str | None,
                       planar_set: str | None, speed: str | None, exclude: str | None) -> tuple[dict, list[str]]:
    """The command's options as ids for the website to start from, and the ones that match nothing."""
    chosen: dict = {}
    unknown: list[str] = []
    if character:
        name = matching.find(character, assets.character_names("hsr"))
        cid = optimize.character_id(assets, name) if name else None
        chosen["character"] = cid
        if not cid:
            unknown.append(character)
    ids = optimize.set_ids(assets)
    for key, typed, planar in (("relic_set", relic_set, False), ("planar_set", planar_set, True)):
        if typed:
            name = matching.find(typed, optimize.set_names(assets, planar=planar))
            chosen[key] = ids.get(name) if name else None
            if not name:
                unknown.append(typed)
    if speed in ("on", "off"):
        chosen["speed"] = speed == "on"
    if exclude:
        names, missing = excluded_names(exclude, [c.name for c in characters])
        chosen["exclude"] = [c.character_id for c in characters if c.name in names]
        unknown += missing
    return {k: v for k, v in chosen.items() if v is not None}, unknown


def web_link_text(uid: str, characters: int, linked: bool, unknown: list[str]) -> str:
    """The private reply that carries the optimizer link."""
    lines = [f"Your relic optimizer for UID {uid} is ready, with the relics of {characters} characters.",
             "-# The link is for you only and works for 2 hours. Running `/hsr-optimize` again makes a new one."]
    if not linked:
        lines.append("-# Only the showcase characters' relics are visible. With `/hoyolab link`, every character's "
                     "relics can be used.")
    if unknown:
        lines.append(f"-# Not found, so not picked on the page: {', '.join(unknown)}.")
    return "\n".join(lines)


def make_optimize_command(web_on: bool = False) -> app_commands.Command:
    """/hsr-optimize. With the website on, it answers with a private link to the optimizer page and every option is
    optional (given ones are picked there already); without it, it answers with the optimized card as before."""
    game = "hsr"

    async def in_discord(interaction: discord.Interaction, character: str, relic_set: str | None = None,
                         planar_set: str | None = None, speed: str | None = None, uid: str | None = None,
                         server: str | None = None, exclude: str | None = None) -> None:
        """The answer in Discord: the optimized card (when the website is off)."""
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        uid = resolve_uid(bot.claims, interaction.user.id, game, uid, bot.links, server)
        if uid is None:
            await interaction.response.send_message(no_uid_message(bot, interaction.user.id, game, server), ephemeral=True)
            return
        if not UID_RE.match(uid):
            await interaction.response.send_message("A UID is 8 to 10 digits, like `618285856`.", ephemeral=True)
            return
        sets: dict[bool, str | None] = {}
        for planar, typed in ((False, relic_set), (True, planar_set)):
            kind = "planar" if planar else "relic"
            if typed:
                sets[planar] = matching.find(typed, optimize.set_names(bot.assets, planar=planar))
                problem = f"I don't know a {kind} set called **{typed}**. Pick one from the list."
            else:  # the set the game itself recommends first for this character
                name = matching.find(character, bot.assets.character_names(game)) or ""
                sets[planar] = next(iter(optimize.recommended(bot.assets, bot.effective.recommended_sets, name, planar)), None)
                problem = f"The game recommends no {kind} set for **{character}** that I know of. Pick one from the list."
            if not sets[planar]:
                await interaction.response.send_message(problem, ephemeral=True)
                return
        if not bot.access.is_owner(interaction.user.id):
            next_free = bot.lookups.take(interaction.user.id)
            if next_free is not None:
                await interaction.response.send_message(
                    f"You've used your {bot.lookups.per_hour} lookups for this hour. "
                    f"You can look up again <t:{math.ceil(next_free)}:R>.",
                    ephemeral=True,
                )
                return
        await interaction.response.defer(thinking=True)

        profile, extra = await hsr_characters(bot, uid)
        if not profile.characters:
            await interaction.followup.send(NO_CHARACTERS)
            return
        match = pick(bot, game, profile, character)
        target = next((c for c in profile.characters if c.name == match), None)
        if target is None:
            target = bot.unreleased.build(bot.assets, game, matching.find(character, bot.assets.character_names(game)) or "")
        if target is None:  # not owned: fully built, with no eidolons
            target = await bot.unreleased.unowned(bot.session, bot.assets, game,
                                                  matching.find(character, bot.assets.character_names(game)) or "")
        if target is None:
            await interaction.followup.send(f"**{character}** isn't among {profile.nickname}'s characters.")
            return
        excluded, unknown = excluded_names(exclude, [c.name for c in profile.characters])
        if unknown:
            await interaction.followup.send(f"I can't exclude **{', '.join(unknown)}**: not among {profile.nickname}'s "
                                            "characters. Separate several names with commas.")
            return
        try:
            result = await asyncio.to_thread(optimize.optimize, bot.assets, target, profile.characters, sets[False],
                                             sets[True],
                                             optimize.with_speed(bot.effective.wanted(target),
                                                                 {"on": True, "off": False}.get(speed or "")),
                                             set(excluded))
        except optimize.OptimizeError as exc:
            hint = "" if extra else ("\nOnly the showcase characters' relics are visible. With `/hoyolab link`, every "
                                    "character's relics can be used.")
            await interaction.followup.send(str(exc) + hint)
            return
        view = discord.ui.View(timeout=None)
        view.add_item(discord.ui.Button(label="Open on Enka.Network", url=profile.profile_url))
        content = optimize_text(result, target, sets[False], sets[True])
        if excluded:
            content += f"\n-# Left alone: the relics of {', '.join(excluded)}."
        content += "\n" + WEB_OFF_NOTE
        try:
            png = await bot.cards.render(profile, result.build)
        except Exception:
            log.exception("Could not draw the optimized card for %s", result.build.name)
            pieces = await bot.set_emojis.for_pieces(result.build)
            await interaction.followup.send(content=content, embed=build_embed(profile, result.build, piece_emojis=pieces), view=view)
            return
        await interaction.followup.send(content=content, view=view, file=discord.File(io.BytesIO(png), filename="build.png"))

    async def on_web(interaction: discord.Interaction, character: str | None = None, relic_set: str | None = None,
                     planar_set: str | None = None, speed: str | None = None, uid: str | None = None,
                     server: str | None = None, exclude: str | None = None) -> None:
        """The answer with the website on: a private link to the optimizer page, for this account."""
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        uid = resolve_uid(bot.claims, interaction.user.id, game, uid, bot.links, server)
        if uid is None:
            await interaction.response.send_message(no_uid_message(bot, interaction.user.id, game, server), ephemeral=True)
            return
        if not UID_RE.match(uid):
            await interaction.response.send_message("A UID is 8 to 10 digits, like `618285856`.", ephemeral=True)
            return
        if not bot.access.is_owner(interaction.user.id):
            next_free = bot.lookups.take(interaction.user.id)
            if next_free is not None:
                await interaction.response.send_message(
                    f"You've used your {bot.lookups.per_hour} lookups for this hour. "
                    f"You can look up again <t:{math.ceil(next_free)}:R>.",
                    ephemeral=True,
                )
                return
        await interaction.response.defer(ephemeral=True, thinking=True)
        profile, extra = await hsr_characters(bot, uid)
        if not profile.characters:
            await interaction.followup.send(NO_CHARACTERS, ephemeral=True)
            return
        preselect, unknown = optimize_preselect(bot.assets, profile.characters, character, relic_set, planar_set, speed,
                                                exclude)
        session = bot.web.sessions.create(interaction.user.id, uid, profile.characters, preselect)
        view = discord.ui.View(timeout=None)
        view.add_item(discord.ui.Button(label="Open the optimizer", url=bot.web.link(session)))
        await interaction.followup.send(web_link_text(uid, len(profile.characters), bool(extra), unknown), view=view,
                                        ephemeral=True)

    if web_on:
        async def command(interaction: discord.Interaction, character: str | None = None, relic_set: str | None = None,
                          planar_set: str | None = None, speed: str | None = None, uid: str | None = None,
                          server: str | None = None, exclude: str | None = None) -> None:
            await on_web(interaction, character, relic_set, planar_set, speed, uid, server, exclude)
        description = "Open the relic optimizer page for your account: any character, team and sets"
    else:
        async def command(interaction: discord.Interaction, character: str, relic_set: str | None = None,
                          planar_set: str | None = None, speed: str | None = None, uid: str | None = None,
                          server: str | None = None, exclude: str | None = None) -> None:
            await in_discord(interaction, character, relic_set, planar_set, speed, uid, server, exclude)
        description = "Find a character's best relics of two sets among the ones your characters wear"
    command = app_commands.choices(server=SERVER_CHOICES, speed=[app_commands.Choice(name="On", value="on"),
                                                                 app_commands.Choice(name="Off", value="off")])(command)
    command = app_commands.describe(
        character="The character to gear up" + (". Leave empty to pick one on the page" if web_on else ""),
        relic_set="The 4-piece relic set to use. Leave empty for the one the game recommends first",
        planar_set="The 2-piece planar ornament set to use. Leave empty for the one the game recommends first",
        speed="Count Speed in the score? Leave empty to count it only for characters who build Speed",
        uid="In-game UID. Leave empty to use the one you claimed with /hsr-claim",
        server=SERVER_HELP,
        exclude="Characters whose relics must stay on them, separated by commas (e.g. Acheron, Kafka)",
    )(command)
    command = app_commands.command(name="hsr-optimize", description=description)(command)

    @command.autocomplete("character")
    async def character_autocomplete(interaction: discord.Interaction, current: str):
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        uid = resolve_uid(bot.claims, interaction.user.id, game, getattr(interaction.namespace, "uid", None), bot.links,
                          getattr(interaction.namespace, "server", None)) or ""
        names: list[str] = []
        if UID_RE.match(uid):
            names = [c.name for c in getattr(bot.enka.cached(game, uid), "characters", [])]
            names += [b.name for b in (bot.hoyolab.cached(game, uid) if bot.hoyolab.available(game, uid) else None) or []]
        names = list(dict.fromkeys(names + bot.assets.character_names(game)))
        return [app_commands.Choice(name=n, value=n) for n in matching.suggest(current, names)]

    def set_autocomplete(planar: bool):
        async def suggest(interaction: discord.Interaction, current: str):
            """Every set, with the ones the game recommends for the chosen character first."""
            bot: HoyoBot = interaction.client  # type: ignore[assignment]
            names = optimize.set_names(bot.assets, planar)
            typed = getattr(interaction.namespace, "character", None) or ""
            who = matching.find(typed, bot.assets.character_names(game)) if typed else None
            best = optimize.recommended(bot.assets, bot.effective.recommended_sets, who, planar) if who else []
            names = best + [n for n in names if n not in best]
            return [app_commands.Choice(name=(f"{n} (recommended)" if n in best else n)[:100], value=n[:100])
                    for n in matching.suggest(current, names)]
        return suggest

    @command.autocomplete("exclude")
    async def exclude_autocomplete(interaction: discord.Interaction, current: str):
        """Completes the name after the last comma, keeping the ones before it."""
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        uid = resolve_uid(bot.claims, interaction.user.id, game, getattr(interaction.namespace, "uid", None), bot.links,
                          getattr(interaction.namespace, "server", None)) or ""
        names: list[str] = []
        if UID_RE.match(uid):
            names = [c.name for c in getattr(bot.enka.cached(game, uid), "characters", [])]
            names += [b.name for b in (bot.hoyolab.cached(game, uid) if bot.hoyolab.available(game, uid) else None) or []]
        names = list(dict.fromkeys(names)) or bot.assets.character_names(game)
        *done, last = [part.strip() for part in current.split(",")]
        done = [d for d in done if d]
        options = []
        for name in matching.suggest(last, [n for n in names if n not in done]):
            value = ", ".join([*done, name])
            if len(value) <= 100:
                options.append(app_commands.Choice(name=value, value=value))
        return options[:25]

    command.autocomplete("relic_set")(set_autocomplete(False))
    command.autocomplete("planar_set")(set_autocomplete(True))
    return command


def make_records_command(game: str) -> app_commands.Command:
    keys = [m.key for m in records.MODES[game]]
    modes_help = ", ".join(f"{m.key} ({m.title})" for m in records.MODES[game])

    @app_commands.command(name=f"{game}-records", description=f"Show a player's {GAME_NAMES[game]} battle records")
    @app_commands.describe(
        modes=f"Which modes, e.g. `{' '.join(keys[:2])}`. Leave empty for all: {modes_help}"[:100],
        uid="In-game UID. Leave empty to use the one you claimed with /" + game + "-claim",
        server=SERVER_HELP,
    )
    @app_commands.choices(server=SERVER_CHOICES)
    async def command(interaction: discord.Interaction, modes: str | None = None, uid: str | None = None,
                      server: str | None = None) -> None:
        picked, unknown = records.parse_modes(game, modes)
        if unknown:
            await interaction.response.send_message(
                f"I don't know `{' '.join(unknown)}`. The modes are: {modes_help}.", ephemeral=True)
            return
        await send_records(interaction, game, picked, uid, server)

    @command.autocomplete("modes")
    async def modes_autocomplete(interaction: discord.Interaction, current: str):
        """Completes the last word typed, keeping the ones before it."""
        words = current.split()
        done = words if current.endswith(" ") or not words else words[:-1]
        last = "" if current.endswith(" ") or not words else words[-1].lower()
        prefix = " ".join(done)
        options = []
        for m in records.MODES[game]:
            if m.key in done or not m.key.startswith(last):
                continue
            value = f"{prefix} {m.key}".strip()
            options.append(app_commands.Choice(name=f"{value}  ({m.title})"[:100], value=value))
        if not done and not last:
            options.insert(0, app_commands.Choice(name="All modes", value=" ".join(keys)))
        return options[:25]

    return command


def make_mode_command(game: str, mode: records.Mode) -> app_commands.Command:
    """One mode's record: /hsr-moc, /hsr-pf, /hsr-apoc, /hsr-aa, /zzz-sd or /zzz-da."""

    @app_commands.command(name=f"{game}-{mode.key}", description=f"Show a player's {mode.title} record")
    @app_commands.describe(uid=f"In-game UID. Leave empty to use the one you claimed with /{game}-claim", server=SERVER_HELP)
    @app_commands.choices(server=SERVER_CHOICES)
    async def command(interaction: discord.Interaction, uid: str | None = None, server: str | None = None) -> None:
        await send_records(interaction, game, [mode.key], uid, server)

    return command


async def send_records(interaction: discord.Interaction, game: str, picked: list[str], uid: str | None,
                       server: str | None) -> None:
    """Reads these modes' records from HoYoLAB and sends them as one picture."""
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    uid = resolve_uid(bot.claims, interaction.user.id, game, uid, bot.links, server)
    if uid is None:
        await interaction.response.send_message(no_uid_message(bot, interaction.user.id, game, server), ephemeral=True)
        return
    if not UID_RE.match(uid):
        await interaction.response.send_message("A UID is 8 to 10 digits, like `618285856`.", ephemeral=True)
        return
    if not bot.hoyolab.available(game, uid):
        await interaction.response.send_message(
            "Battle records come from HoYoLAB. Link your account with `/hoyolab link` to see your own.", ephemeral=True)
        return
    if not bot.access.is_owner(interaction.user.id):
        next_free = bot.lookups.take(interaction.user.id)
        if next_free is not None:
            await interaction.response.send_message(
                f"You've used your {bot.lookups.per_hour} lookups for this hour. "
                f"You can look up again <t:{math.ceil(next_free)}:R>.",
                ephemeral=True,
            )
            return
    await interaction.response.defer(thinking=True)
    # The records, the player's characters (for weapon copies: HoYoLAB's list if it shares it, else their
    # showcase) and the in-game name from Enka are read at the same time; a recent Enka lookup is reused
    started = time.perf_counter()

    async def hoyolab_builds() -> list[CharacterBuild]:
        if game == "zzz":  # ZZZ asks HoYoLAB once per agent, so only the agents in the records are read, after them
            return []
        try:
            return await bot.hoyolab.fetch(game, uid)
        except HoyolabError:
            return []

    async def enka_profile():
        if (cached := bot.enka.cached(game, uid)) is not None:
            return cached
        try:
            return await bot.enka.fetch(game, uid)
        except Exception as exc:
            log.info("No Enka profile for %s %s: %s", game, uid, exc)
            return None

    found, builds, profile = await asyncio.gather(bot.hoyolab.records(game, uid, picked), hoyolab_builds(),
                                                  enka_profile(), return_exceptions=True)
    if isinstance(found, HoyolabError):
        await interaction.followup.send(str(found))
        return
    if isinstance(found, BaseException):
        raise found
    builds = list(builds) if isinstance(builds, list) else []
    profile = None if isinstance(profile, BaseException) else profile
    lookup = {"zzz": bot.zzz_enemies, "hsr": bot.hsr_enemies}.get(game)
    unseasoned = [r for r in found if lookup and any(not t.attempted for t in r.teams)
                  and (not (r.season_id or r.starts) or "–" not in r.season)]
    if unseasoned:  # a mode not played that HoYoLAB sent without its season (or its dates): the one running now
        now = records.server_now(game, uid)
        seasons = await asyncio.gather(*(lookup.current_season(bot.session, r.mode, now) for r in unseasoned))
        for r, season in zip(unseasoned, seasons):
            if season:
                records.set_season(r, season)
    if game == "zzz":  # the agents' builds, and each battle's boss with its level and HP, at the same time
        ids = list(dict.fromkeys(m.id for r in found for t in r.teams for m in t.members))
        looked = [r for r in found if r.teams and (r.season_id or r.starts)]
        builds, *enemies = await asyncio.gather(
            bot.hoyolab.zzz_agents(uid, ids),
            *(bot.zzz_enemies.enemies(bot.session, r.mode, r.season_id, r.starts) for r in looked))
        for r, e in zip(looked, enemies):
            records.set_enemies(r, e)
    if game == "hsr":  # each node's enemies with their level and HP, from the game data
        looked = [r for r in found if r.season_id]
        enemies = await asyncio.gather(*(bot.hsr_enemies.enemies(bot.session, r.mode, r.season_id, r.floor_id, r.floor_no)
                                         for r in looked))
        for r, e in zip(looked, enemies):
            records.set_enemies(r, e)
    for r in found:  # the nodes not attempted yet: kept where the game data knows their enemies
        records.settle(r)
    read = time.perf_counter()
    if profile:
        builds += profile.characters
    records.fill_copies(found, builds)
    try:
        png = await bot.cards.render_records(game, uid, found, profile.nickname if profile else None)
    except Exception:
        log.exception("Could not draw the %s battle records for %s", game, uid)
        await interaction.followup.send("Something went wrong drawing the battle records. Try again later.")
        return
    await interaction.followup.send(file=discord.File(io.BytesIO(png), filename="records.png"))
    log.info("%s records for %s: read in %.1fs, drawn and sent in %.1fs", game, uid, read - started, time.perf_counter() - read)


def make_stats_command(game: str) -> app_commands.Command:
    @app_commands.command(name=f"{game}-stats", description=f"Show a player's {GAME_NAMES[game]} HoYoLAB profile")
    @app_commands.describe(uid="In-game UID. Leave empty to use the one you claimed with /" + game + "-claim", server=SERVER_HELP)
    @app_commands.choices(server=SERVER_CHOICES)
    async def command(interaction: discord.Interaction, uid: str | None = None, server: str | None = None) -> None:
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        uid = resolve_uid(bot.claims, interaction.user.id, game, uid, bot.links, server)
        if uid is None:
            await interaction.response.send_message(no_uid_message(bot, interaction.user.id, game, server), ephemeral=True)
            return
        if not UID_RE.match(uid):
            await interaction.response.send_message("A UID is 8 to 10 digits, like `618285856`.", ephemeral=True)
            return
        if not bot.hoyolab.available(game, uid):
            await interaction.response.send_message(
                "Profiles come from HoYoLAB. Link your account with `/hoyolab link` to see your own.", ephemeral=True)
            return
        if not bot.access.is_owner(interaction.user.id):
            next_free = bot.lookups.take(interaction.user.id)
            if next_free is not None:
                await interaction.response.send_message(
                    f"You've used your {bot.lookups.per_hour} lookups for this hour. "
                    f"You can look up again <t:{math.ceil(next_free)}:R>.", ephemeral=True)
                return
        await interaction.response.defer(thinking=True)

        async def enka_profile():  # the in-game profile: name, level, signature, profile picture and name card
            if (cached := bot.enka.cached(game, uid)) is not None:
                return cached
            try:
                return await bot.enka.fetch(game, uid)
            except Exception as exc:
                log.info("No Enka profile for %s %s: %s", game, uid, exc)
                return None

        found, enka = await asyncio.gather(bot.hoyolab.profile(game, uid), enka_profile(), return_exceptions=True)
        if isinstance(found, HoyolabError):
            await interaction.followup.send(str(found))
            return
        if isinstance(found, BaseException):
            raise found
        if not isinstance(enka, BaseException) and enka is not None:  # signature, profile picture, name card, ...
            add_enka(found, bot.assets, enka.player, enka.nickname, enka.level)
        try:
            png = await bot.cards.render_stats(found)
        except Exception:
            log.exception("Could not draw the %s profile for %s", game, uid)
            await interaction.followup.send("Something went wrong drawing the profile. Try again later.")
            return
        await interaction.followup.send(file=discord.File(io.BytesIO(png), filename="stats.png"))

    return command


ENKA_FAILED = "Something went wrong reading that profile on Enka.Network."


async def showcase(bot: HoyoBot, game: str, uid: str) -> tuple[PlayerProfile | None, str | None, str | None]:
    """The player's Enka.Network showcase, a note for the reply when it isn't a fresh one, and the error when there
    is no showcase at all.

    When Enka can't be read just now (timeouts, rate limits, maintenance, a response that can't be read), the
    showcase it gave for this UID in the last few hours is used, so the player's showcase characters still show:
    HoYoLAB read with the bot's own login may only add characters, and for other players it often has none or only
    some of them. A showcase with a character the game data doesn't know yet (a new release) makes the game data
    download again, so that character can be looked up by name at once."""
    saved = None
    try:
        profile = await bot.enka.fetch(game, uid)
    except EnkaError as exc:
        if str(exc) in (ERRORS[400], ERRORS[404]) or (saved := bot.enka.last_known(game, uid)) is None:
            return None, None, str(exc)
        log.warning("Enka.Network failed for %s %s (%s); using its showcase from %ds ago", game, uid, exc, saved[1])
        profile = saved[0]
    except Exception:
        log.exception("Failed to load %s profile %s", game, uid)
        if (saved := bot.enka.last_known(game, uid)) is None:
            return None, None, ENKA_FAILED
        profile = saved[0]
    if await learn_new_characters(bot, game, profile):
        profile = (bot.enka.last_known(game, uid) or (profile,))[0]
    note = None
    if saved is not None:
        note = f"-# Enka.Network didn't answer just now, so this is their showcase from <t:{int(time.time() - saved[1])}:R>."
    return profile, note, None


async def learn_new_characters(bot: HoyoBot, game: str, profile: PlayerProfile) -> bool:
    """Downloads the game data again when the showcase has a character it doesn't know yet (a new release, before the
    twice-daily refresh), at most once an hour (shared with the banner check). True when it did."""
    unknown = [c.character_id for c in profile.characters if is_unnamed(c.name)]
    if not unknown or time.monotonic() - bot._banner_refresh <= 3600:
        return False
    bot._banner_refresh = time.monotonic()
    log.info("New characters on a %s showcase, reading the game data again: %s", game, unknown)
    try:
        await bot.assets.refresh(bot.session)
    except Exception:
        log.exception("Could not read the game data again")
        return False
    return True


def pick(bot: HoyoBot, game: str, profile: PlayerProfile, query: str) -> str | None:
    """The character the caller means, if it's in this profile.

    The name is matched against every character in the game first, so a character missing from the showcase
    isn't mistaken for a similar-looking one that is on it.
    """
    names = [c.name for c in profile.characters]
    wanted = matching.find(query, list(dict.fromkeys(names + bot.assets.character_names(game))))
    if wanted in names:
        return wanted
    return None if wanted else matching.find(query, names)


def borrow_problem(game: str, profile: PlayerProfile, build: CharacterBuild, donor: CharacterBuild | None,
                   asked: str) -> str | None:
    """Why the first character can't wear the second one's gear, if they can't."""
    showcase = [c.name for c in profile.characters if borrow.can_borrow(c)]
    if donor is None:
        return f"**{asked}** isn't among {profile.nickname}'s characters, so there's no gear to borrow."
    if donor.name == build.name:
        return f"Pick two different characters: **{build.name}** already wears their own {borrow.GEAR_WORDS[game]}."
    missing = [c.name for c in (build, donor) if not borrow.can_borrow(c)]
    if missing:
        why = ("HoYoLAB doesn't share their relic stats" if game == "hsr" else
               f"only known from HoYoLAB, where {GAME_NAMES[game]} gear can't be swapped yet")
        return (f"**{' and '.join(missing)}** {'is' if len(missing) == 1 else 'are'} {why}. "
                f"These characters can: {', '.join(showcase[:40]) or 'none'}.")
    return None


def hoyolab_first(profile: PlayerProfile, builds: list[CharacterBuild]) -> PlayerProfile:
    """The profile of a linked UID: each showcase character swapped for HoYoLAB's build of them (read with the
    player's own login, so it is their account's own data), in the showcase's order, then the characters only HoYoLAB
    has. Showcase characters HoYoLAB lacks stay. A swapped build keeps the showcase entry when it has none of its own,
    so gear_from still works (Genshin needs it)."""
    by_key = {}
    for b in builds:
        by_key.setdefault(b.character_id, b)
        by_key.setdefault(b.name, b)
    used: set[int] = set()
    characters = []
    for c in profile.characters:
        b = by_key.get(c.character_id) or by_key.get(c.name)
        if b is None or id(b) in used:
            characters.append(c)
            continue
        used.add(id(b))
        if not b.raw and c.raw:
            b = dataclasses.replace(b)
            b.raw = c.raw
        if is_unnamed(b.name) and not is_unnamed(c.name):  # read before the game data knew them (a new release)
            b = dataclasses.replace(b, name=c.name)
        characters.append(b)
    characters += [b for b in builds if id(b) not in used and b.name not in {c.name for c in characters}]
    return dataclasses.replace(profile, characters=characters)


def with_hoyolab(profile: PlayerProfile, builds: list[CharacterBuild]) -> PlayerProfile:
    """The profile with HoYoLAB's characters added after the showcase ones (which are kept as they are)."""
    have = {c.character_id for c in profile.characters} | {c.name for c in profile.characters}
    extra = [b for b in builds if b.character_id not in have and b.name not in have]
    return dataclasses.replace(profile, characters=[*profile.characters, *extra])


SERVERS = ("America", "Europe", "Asia", "TW/HK/MO")
SERVER_CHOICES = [app_commands.Choice(name=s, value=s) for s in SERVERS]
SERVER_HELP = "Which of your accounts, if you have one on several servers. Leave empty for your first"


def my_uids(claims: ClaimStore, links: LinkStore | None, user_id: int, game: str) -> list[str]:
    """The caller's own UIDs for this game: the claimed one first, then any from their linked HoYoLAB account
    (one per server), in the order they were added."""
    linked = ((links.uids(user_id) if links else None) or {}).get(game) or []
    return list(dict.fromkeys(u for u in [claims.get(user_id, game), *linked] if u))


def resolve_uid(claims: ClaimStore, user_id: int, game: str, typed: str | None, links: LinkStore | None = None,
                server: str | None = None) -> str | None:
    """A typed UID wins; otherwise the caller's own UID on the chosen server, or their first one."""
    typed = str(typed or "").strip()
    if typed:
        return typed
    mine = my_uids(claims, links, user_id, game)
    if server:
        return next((u for u in mine if server_name(game, u) == server), None)
    return mine[0] if mine else None


def no_uid_message(bot, user_id: int, game: str, server: str | None) -> str:
    mine = my_uids(bot.claims, bot.links, user_id, game)
    if server and mine:
        have = ", ".join(f"{server_name(game, u) or '?'} ({u})" for u in mine)
        return f"You have no {GAME_NAMES[game]} UID on {server}. Yours: {have}."
    return f"Add a `uid`, or claim your own once with `/{game}-claim` (or `/hoyolab link`) so you can leave it out."


def make_claim_command(game: str) -> app_commands.Command:
    @app_commands.command(
        name=f"{game}-claim",
        description=f"Save your {GAME_NAMES[game]} UID so /{game} shows your own characters",
    )
    @app_commands.describe(uid="Your in-game UID")
    async def claim(interaction: discord.Interaction, uid: str) -> None:
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        uid = uid.strip()
        if not UID_RE.match(uid):
            await interaction.response.send_message("A UID is 8 to 10 digits, like `618285856`.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        name = f"UID {uid}"
        try:
            profile = await bot.enka.fetch(game, uid)
            name = f"**{profile.nickname}** (UID {uid})"
        except EnkaError as exc:
            if str(exc) == ERRORS[404]:
                await interaction.followup.send(f"{exc} Nothing was claimed.")
                return
            # Enka being down shouldn't stop someone from saving their UID.
        except Exception:
            log.exception("Failed to check %s profile %s while claiming", game, uid)
        previous = bot.claims.set(interaction.user.id, game, uid)
        msg = f"Claimed {name} for {GAME_NAMES[game]}. Now `/{game}` with just a character shows your own build."
        if previous and previous != uid:
            msg += f" This replaces UID {previous}."
        await interaction.followup.send(msg)

    return claim


def make_patch_command(game: str) -> app_commands.Command:
    @app_commands.command(name=f"{game}-patch",
                          description=f"Show the current {GAME_NAMES[game]} version, its time left and banners")
    @app_commands.describe(uid=f"Any UID on your server, for its banner times. Leave empty to use your /{game}-claim")
    async def command(interaction: discord.Interaction, uid: str | None = None) -> None:
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        # The calendar is the same for everyone, so it's always the server login's, read ahead of time; the times
        # are then moved to the player's server (their own UID's when none is given)
        uid = resolve_uid(bot.claims, interaction.user.id, game, uid, bot.links)
        await interaction.response.defer(thinking=True)
        try:
            info = await bot.hoyolab.patch(game)
        except HoyolabError as exc:
            await interaction.followup.send(str(exc))
            return
        except Exception:
            log.exception("Could not read the %s version", game)
            await interaction.followup.send("Something went wrong reading the current version. Try again later.")
            return
        # Mid-version banner switches happen at the same local time on every server, so move them to the player's
        server = server_name(game, uid) if uid else None
        info = dataclasses.replace(patch.for_server(info, info.server, server), now=dt.datetime.now(dt.timezone.utc),
                                   timezone=bot.timezones.get(interaction.user.id))
        try:
            png = await bot.cards.render_patch(info)
        except Exception:
            log.exception("Could not draw the %s patch card", game)
            await interaction.followup.send(embed=patch.patch_embed(info))
            return
        text = f"Version {info.version} ends <t:{int(info.end.timestamp())}:f> (<t:{int(info.end.timestamp())}:R>)" if info.end else ""
        await interaction.followup.send(text, file=discord.File(io.BytesIO(png), filename="patch.png"))

    return command


def make_news_command(game: str) -> app_commands.Command:
    @app_commands.command(name=f"{game}-news",
                          description=f"Post every new {GAME_NAMES[game]} YouTube video in a channel (owner only)")
    @app_commands.describe(channel="Where to post them. Leave empty to stop posting them in this server")
    @app_commands.allowed_installs(guilds=True, users=False)
    @app_commands.allowed_contexts(guilds=True, dms=False, private_channels=False)
    async def command(interaction: discord.Interaction, channel: app_commands.AppCommandChannel | None = None) -> None:
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        if not bot.access.is_owner(interaction.user.id):
            await interaction.response.send_message("Only the bot's owner can choose where news is posted.", ephemeral=True)
            return
        if interaction.guild_id is None:
            await interaction.response.send_message("Use this in a server the bot is in.", ephemeral=True)
            return
        if channel is None:
            old = bot.news.set(game, interaction.guild_id, None)
            text = (f"I'll stop posting {GAME_NAMES[game]} videos in <#{old}>." if old else
                    f"{GAME_NAMES[game]} videos weren't being posted in this server.")
            await interaction.response.send_message(text, ephemeral=True)
            return
        if channel.type not in (discord.ChannelType.text, discord.ChannelType.news):
            await interaction.response.send_message("Pick a text channel.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        # The bot keeps no server cache, so the channel is fetched; posting a first line there checks it may post
        try:
            target = await bot.fetch_channel(channel.id)
            await target.send(f"I'll post every new {GAME_NAMES[game]} YouTube video here.")
        except discord.HTTPException as exc:
            log.info("Can't post %s news in %s: %s", game, channel.id, exc)
            if exc.code == 50001:  # Missing Access: not a member of the server, or can't see the channel
                why = ("I can't see that channel. Either the bot isn't a member of this server (added only to your"
                       " account, not to the server), or the channel hides it: let its role **View Channel** there.")
            elif exc.code == 50013:  # Missing Permissions
                why = "I can see that channel but may not post there: let the bot's role **Send Messages** and **Embed Links** there."
            else:
                why = f"Discord said: {exc.text or exc.status}."
            await interaction.followup.send(f"I can't post in {channel.mention}. {why}")
            return
        old = bot.news.set(game, interaction.guild_id, channel.id)
        text = f"Every new {GAME_NAMES[game]} YouTube video will be posted in {channel.mention}."
        if old and old != channel.id:
            text += f" (Instead of <#{old}>.)"
        await interaction.followup.send(text)

    return command


@app_commands.command(name="help", description="How to use the bot")
async def help_command(interaction: discord.Interaction) -> None:
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    embeds, files, view = guide_message(bot.user.name if bot.user else "the bot", bot.lookups.per_hour,
                                        bot.application_id, welcome=False, owner=bot.access.is_owner(interaction.user.id),
                                        web_on=getattr(bot, "web", None) is not None)
    await interaction.response.send_message(embeds=embeds, files=files, view=view, ephemeral=True)


@app_commands.command(name="timezone", description="Set your time zone, for the times on the patch cards")
@app_commands.describe(zone="A city (Berlin), zone (America/New_York) or offset (UTC+2); 'server' to reset")
async def timezone_command(interaction: discord.Interaction, zone: str | None = None) -> None:
    """Discord doesn't tell bots anyone's time zone, so people pick theirs; without one the cards keep their server's clock."""
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    user = interaction.user.id
    now = dt.datetime.now(dt.timezone.utc)
    if not zone:
        mine = bot.timezones.get(user)
        text = (f"Your time zone is **{mine}** (it's {now.astimezone(timezones.zone(mine)):%H:%M} there)." if mine and timezones.zone(mine)
                else "You haven't set a time zone, so the patch cards show your server's clock.")
        await interaction.response.send_message(text + " Change it with `/timezone zone:`.", ephemeral=True)
        return
    if zone.strip().lower() in ("server", "reset", "none", "off"):
        bot.timezones.set(user, None)
        await interaction.response.send_message("Done. The patch cards show your server's clock again.", ephemeral=True)
        return
    name = timezones.parse(zone)
    if name is None:
        await interaction.response.send_message(f"I don't know the time zone \"{zone}\". Try a city like Berlin or an "
                                                "offset like UTC+2.", ephemeral=True)
        return
    bot.timezones.set(user, name)
    local = now.astimezone(timezones.zone(name))
    await interaction.response.send_message(f"Saved **{name}** (it's {local:%H:%M} there now). The patch cards will show "
                                            "times in your time zone.", ephemeral=True)


@timezone_command.autocomplete("zone")
async def timezone_autocomplete(interaction: discord.Interaction, current: str):
    return [app_commands.Choice(name=n, value=n) for n in timezones.suggest(current)]


PAT_LINES = (
    "Th-thank you, Proxy. That was... acceptable. You may continue.",
    "Thank you for the pat, Proxy. My processing efficiency just went up by 12%.",
    "Hmph. Thank you, Proxy. I'll pretend I didn't enjoy that.",
    "Thank you, Proxy~ Fairy will remember this kindness.",
)


@app_commands.command(name="pat", description="Pat Fairy")
async def pat_command(interaction: discord.Interaction) -> None:
    """Fairy enjoys it: her thanks with her happy face as a sticker-sized picture, in one message. (Bots can't send
    real stickers in command replies, and an emoji next to text shows small.)"""
    await interaction.response.send_message(random.choice(PAT_LINES),
                                            file=discord.File(ART / "fairy-happy.png", filename="fairy-happy.png"))


SCOLD_OWNER_ONLY = "Only the bot's owner can choose who Fairy scolds for."


def hsr_character_names(bot: HoyoBot) -> dict[str, str]:
    """Every Star Rail character ID and its name, from the game data (the beta's characters too)."""
    names = {}
    for cid, info in bot.assets.data.get("hsr_characters", {}).items():
        name = info.get("Name") or bot.assets.hsr_text(info.get("AvatarName", {}).get("Hash"))
        if name and "{" not in name:
            names[str(cid)] = name
    return names


@app_commands.command(name="scold-enable", description="Let people make Fairy scold for missing MVP units (owner only)")
@app_commands.describe(users="The people to enable: @mentions or user IDs, several at once",
                       text="What Fairy says, e.g. 'shame on you'. She adds 'for not pulling ...' after it")
async def scold_enable_command(interaction: discord.Interaction, users: str, text: str) -> None:
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    if not bot.access.is_owner(interaction.user.id):
        await interaction.response.send_message(SCOLD_OWNER_ONLY, ephemeral=True)
        return
    ids = scold.parse_users(users)
    text = " ".join(text.split())
    if not ids or not text:
        await interaction.response.send_message("Name at least one person (@mention or user ID) and a scold text.",
                                                ephemeral=True)
        return
    bot.scold.enable(ids, text[:1500])
    who = " ".join(f"<@{u}>" for u in ids)
    await interaction.response.send_message(
        f"{who} can now use `/scold`. Fairy will say: \"{text[:1500]} for not pulling ...\"",
        ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


@app_commands.command(name="scold-disable", description="Stop people from using /scold (owner only)")
@app_commands.describe(users="The people to disable: @mentions or user IDs, several at once")
async def scold_disable_command(interaction: discord.Interaction, users: str) -> None:
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    if not bot.access.is_owner(interaction.user.id):
        await interaction.response.send_message(SCOLD_OWNER_ONLY, ephemeral=True)
        return
    ids = scold.parse_users(users)
    if not ids:
        await interaction.response.send_message("Name at least one person (@mention or user ID).", ephemeral=True)
        return
    removed = bot.scold.disable(ids)
    others = [u for u in ids if u not in removed]
    msg = (f"{' '.join(f'<@{u}>' for u in removed)} can no longer use `/scold`." if removed else "")
    if others:
        msg += f"\n{' '.join(f'<@{u}>' for u in others)} weren't enabled."
    await interaction.response.send_message(msg.strip(), ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


@app_commands.command(name="scold-list", description="Show who can use /scold and their scold text (owner only)")
async def scold_list_command(interaction: discord.Interaction) -> None:
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    if not bot.access.is_owner(interaction.user.id):
        await interaction.response.send_message(SCOLD_OWNER_ONLY, ephemeral=True)
        return
    lines = [f"• <@{uid}>: {text}" for uid, text in bot.scold.enabled.items()]
    msg = ("These people can use `/scold`:\n" + "\n".join(lines)) if lines else (
        "Nobody can use `/scold` yet. Enable people with `/scold-enable`.")
    names = hsr_character_names(bot)
    mvp = list(dict.fromkeys(names.get(c, c) for c in bot.scold.mvp))
    msg += f"\nMVP list: {', '.join(mvp) if mvp else 'empty (set it with `/hsr-mvp`)'}."
    await interaction.response.send_message(msg[:2000], ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


@app_commands.command(name="hsr-mvp", description="Set the Star Rail characters everyone should own, for /scold (owner only)")
@app_commands.describe(characters="Characters separated by commas (e.g. Acheron, Castorice). Replaces the whole list; "
                                  "leave empty to see it")
async def hsr_mvp_command(interaction: discord.Interaction, characters: str | None = None) -> None:
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    if not bot.access.is_owner(interaction.user.id):
        await interaction.response.send_message("Only the bot's owner can change the MVP list.", ephemeral=True)
        return
    names = hsr_character_names(bot)
    if not (characters or "").strip():
        mvp = list(dict.fromkeys(names.get(c, c) for c in bot.scold.mvp))
        await interaction.response.send_message(
            f"The MVP list: {', '.join(mvp)}." if mvp else "The MVP list is empty. Set it with `/hsr-mvp characters:`.",
            ephemeral=True)
        return
    by_name = scold.name_ids(names)
    found, unknown = excluded_names(characters, sorted(by_name))
    if not found:
        await interaction.response.send_message(
            f"I don't know **{', '.join(unknown)}**. Nothing was changed. Separate several names with commas.",
            ephemeral=True)
        return
    bot.scold.set_mvp([cid for name in found for cid in by_name[name]])
    msg = f"The MVP list is now: {', '.join(found)}."
    if unknown:
        msg += f"\nI didn't recognise **{', '.join(unknown)}**, so they were left out."
    await interaction.response.send_message(msg, ephemeral=True)


@hsr_mvp_command.autocomplete("characters")
async def hsr_mvp_autocomplete(interaction: discord.Interaction, current: str):
    """Completes the name after the last comma, keeping the ones before it."""
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    *done, last = [part.strip() for part in current.split(",")]
    done = [d for d in done if d]
    options = []
    for name in matching.suggest(last, [n for n in bot.assets.character_names("hsr") if n not in done]):
        value = ", ".join([*done, name])
        if len(value) <= 100:
            options.append(app_commands.Choice(name=value, value=value))
    return options[:25]


async def scold_roster(bot: HoyoBot, uids: list[str]) -> tuple[set[str] | None, str]:
    """Every Star Rail character ID the person owns, read from HoYoLAB the same way the other commands do
    (hoyolab.available/fetch: their own /hoyolab link, else the bot's HOYOLAB_COOKIES login), trying their UIDs in
    order (claimed first). Returns (None, the UID for Enka) when HoYoLAB can't tell, logging why."""
    for uid in uids:
        if not bot.hoyolab.available("hsr", uid):
            log.warning("/scold: no HoYoLAB login can read hsr %s (not linked and no HOYOLAB_COOKIES)", uid)
            continue
        try:
            return {b.character_id for b in await bot.hoyolab.fetch("hsr", uid)}, uid
        except HoyolabError as exc:
            log.warning("/scold: HoYoLAB couldn't read hsr %s, using the Enka showcase: %s", uid, exc)
        except Exception:
            log.exception("/scold: HoYoLAB failed for hsr %s, using the Enka showcase", uid)
    return None, uids[0]


@app_commands.command(name="scold", description="Have Fairy scold someone for the MVP Star Rail characters they lack")
@app_commands.describe(user="Who to scold. Leave empty to scold yourself")
async def scold_command(interaction: discord.Interaction, user: discord.User | None = None) -> None:
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    caller = interaction.user.id
    owner = bot.access.is_owner(caller)
    target = user or interaction.user
    text = bot.scold.text(caller)
    if text is None and not owner:
        await interaction.response.send_message(scold.NOT_ENABLED, ephemeral=True)
        return
    if text is None:  # the owner, not enabled themselves
        text = bot.scold.text(target.id) or scold.DEFAULT_TEXT
    if not bot.scold.mvp:
        await interaction.response.send_message("The MVP list is empty, so there's nothing to scold for. "
                                                "The owner sets it with `/hsr-mvp`.", ephemeral=True)
        return
    uids = my_uids(bot.claims, bot.links, target.id, "hsr")  # the claimed UID first, then any linked ones
    if not uids:
        await interaction.response.send_message(
            f"{target.mention} has no linked or claimed Star Rail account (`/hoyolab link` or `/hsr-claim`), so Fairy "
            "can't check them.", ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
        return
    if not owner:
        next_free = bot.lookups.take(caller)
        if next_free is not None:
            await interaction.response.send_message(
                f"You've used your {bot.lookups.per_hour} lookups for this hour. "
                f"You can look up again <t:{math.ceil(next_free)}:R>.", ephemeral=True)
            return
    await interaction.response.defer(thinking=True)
    owned, uid = await scold_roster(bot, uids)
    showcase = owned is None
    if owned is None:  # only the in-game showcase, from Enka
        try:
            profile = await bot.enka.fetch("hsr", uid)
        except EnkaError as exc:
            await interaction.followup.send(str(exc))
            return
        except Exception:
            log.exception("Failed to load hsr profile %s for /scold", uid)
            await interaction.followup.send("Something went wrong reading that profile. Try again later.")
            return
        owned = {c.character_id for c in profile.characters}
    lacking = scold.missing(bot.scold.mvp, owned, hsr_character_names(bot))
    if lacking:
        content, art = scold.scold_text(target.id, text, lacking, showcase), "fairy-scold.jpg"
    else:
        content, art = scold.nothing_text(target.id, showcase), "fairy-happy.png"
    await interaction.followup.send(content[:2000], file=discord.File(ART / art, filename=art),
                                    allowed_mentions=discord.AllowedMentions(users=[target], everyone=False, roles=False))


GAME_SHORT = {"genshin": "Genshin", "hsr": "Star Rail", "zzz": "ZZZ"}


def describe_uids(uids: dict[str, list[str]]) -> str:
    return ", ".join(f"{GAME_SHORT[g]} {', '.join(u)}" for g, u in uids.items() if u) or "no game accounts"


def claim_linked(claims: ClaimStore, user_id: int, uids: dict[str, list[str]]) -> dict[str, str]:
    """Claims the first linked UID of each game the person hasn't claimed one for yet. Returns what it claimed."""
    claimed = {}
    for game, game_uids in uids.items():
        if game_uids and claims.get(user_id, game) is None:
            claims.set(user_id, game, game_uids[0])
            claimed[game] = game_uids[0]
    return claimed


class LinkModal(discord.ui.Modal, title="Link your HoYoLAB account"):
    """Asks for the three HoYoLAB login cookies in a private form, so they never appear in a chat."""

    ltuid = discord.ui.TextInput(label="ltuid_v2 (a number)", max_length=30)
    ltoken = discord.ui.TextInput(label="ltoken_v2 (starts with v2_)", max_length=400)
    ltmid = discord.ui.TextInput(label="ltmid_v2", max_length=60)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        await interaction.response.defer(ephemeral=True, thinking=True)
        values = [str(v.value).strip().strip('"').strip() for v in (self.ltuid, self.ltoken, self.ltmid)]
        cookies = cookie_string(*values)
        try:
            accounts = await genshin.Client(cookies, lang="en-us").get_game_accounts()
        except genshin.InvalidCookies:
            await interaction.followup.send(
                "Those cookies didn't work. Copy the three values again from hoyolab.com while logged in, then retry.",
                ephemeral=True,
            )
            return
        except Exception:
            log.exception("Could not check HoYoLAB cookies")
            await interaction.followup.send("Couldn't reach HoYoLAB to check them. Try again in a moment.", ephemeral=True)
            return
        uids = games_of(accounts)
        if not uids:
            await interaction.followup.send(
                "That HoYoLAB account has no Genshin, Star Rail or ZZZ accounts linked, so nothing was saved.", ephemeral=True
            )
            return
        previous = bot.links.uids(interaction.user.id) or {}
        bot.links.link(interaction.user.id, cookies, uids)
        bot.hoyolab.forget(previous)
        bot.hoyolab.forget(uids)
        claimed = claim_linked(bot.claims, interaction.user.id, uids)
        msg = (f"Linked: {describe_uids(uids)}. Lookups of these UIDs now use your HoYoLAB data first and can show "
               "every character, not just the showcase, for anyone who looks them up. `/hoyolab unlink` deletes your "
               "cookies from the bot. Logging out of hoyolab.com in that browser ends the link.")
        if claimed:
            msg += f"\nClaimed for you: {describe_uids({g: [u] for g, u in claimed.items()})}."
        if any(len(u) > 1 for u in uids.values()):
            msg += " With accounts on several servers, add `server` to a lookup to pick one; without it you get the first."
        await interaction.followup.send(msg, ephemeral=True)


class HoyolabGroup(app_commands.Group):
    """/hoyolab link, unlink and status: people's own HoYoLAB logins, for their characters off the showcase."""

    def __init__(self) -> None:
        super().__init__(name="hoyolab", description="Show all your characters, not just your showcase")

    @app_commands.command(name="link", description="Link your HoYoLAB account so all your characters can be shown")
    async def link(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_modal(LinkModal())

    @app_commands.command(name="unlink", description="Delete your HoYoLAB cookies from the bot")
    async def unlink(self, interaction: discord.Interaction) -> None:
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        removed = bot.links.unlink(interaction.user.id)
        if removed is None:
            await interaction.response.send_message("You haven't linked a HoYoLAB account.", ephemeral=True)
            return
        bot.hoyolab.forget(removed)
        await interaction.response.send_message(
            "Done, your HoYoLAB cookies are deleted from the bot. To be extra safe, log out of hoyolab.com in your "
            "browser, which makes the old cookies stop working.",
            ephemeral=True,
        )

    @app_commands.command(name="status", description="Show which of your game accounts are linked")
    async def status(self, interaction: discord.Interaction) -> None:
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        uids = bot.links.uids(interaction.user.id)
        msg = f"Linked: {describe_uids(uids)}." if uids is not None else "You haven't linked a HoYoLAB account. Use `/hoyolab link`."
        await interaction.response.send_message(msg, ephemeral=True)


def ping_messages(user_ids: list[int], text: str = "", limit: int = 2000) -> list[str]:
    """The mentions of everyone on the access list, then the text, split so each message fits Discord's limit."""
    chunks, line = [], ""
    for mention in (f"<@{uid}>" for uid in user_ids):
        if len(line) + len(mention) + 1 > limit:
            chunks.append(line)
            line = ""
        line += (" " if line else "") + mention
    text = text[:limit]
    if text and len(line) + len(text) + 1 > limit:
        chunks.append(line)
        line = text
    elif text:
        line += "\n" + text
    chunks.append(line)
    return chunks


class AccessGroup(app_commands.Group):
    """/access add, remove, list, ping and ping-server: who besides the owner may use the bot."""

    def __init__(self) -> None:
        super().__init__(name="access", description="Choose who can use this bot (owner only)")

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.client.access.is_owner(interaction.user.id):
            return True
        await interaction.response.send_message("Only the bot's owner can change who has access.", ephemeral=True)
        return False

    @app_commands.command(name="add", description="Let someone use the bot")
    @app_commands.describe(user="The Discord user to allow")
    async def add(self, interaction: discord.Interaction, user: discord.User) -> None:
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        added = bot.access.add(user.id, user.name)
        msg = f"{user.mention} can now use the bot." if added else f"{user.mention} already had access."
        tag = False
        if added:  # send them a guide to the commands
            try:
                embeds, files, view = guide_message(bot.user.name if bot.user else "the bot", bot.lookups.per_hour,
                                                    bot.application_id, web_on=getattr(bot, "web", None) is not None)
                await user.send(embeds=embeds, files=files, view=view)
                msg += " I sent them a DM with a guide to the commands."
            except discord.HTTPException:
                # Tag them here instead, with a button that shows the guide only to them (not in your own DMs with
                # the bot, where they can't see it).
                tag = not isinstance(getattr(interaction, "channel", None), discord.DMChannel)
                msg += (" I couldn't DM them a guide (their DMs are probably closed), so I tagged them here with a"
                        " button that opens it just for them." if tag else
                        " I couldn't DM them a guide (their DMs are probably closed). Run `/access add` again in a"
                        " channel they can see, or ask them to use `/help`.")
        await interaction.response.send_message(msg, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
        if tag:
            try:
                await interaction.followup.send(
                    f"{user.mention}, you can use **{bot.user.name if bot.user else 'the bot'}** now!"
                    " Fairy couldn't reach your DMs, so press the button to read her guide. Only you will see it.",
                    view=open_guide_view(user.id), allowed_mentions=discord.AllowedMentions(users=[user]),
                )
            except discord.HTTPException:
                log.exception("Could not tag %s in the channel", user.id)

    @app_commands.command(name="remove", description="Stop someone from using the bot")
    @app_commands.describe(user="The Discord user to remove")
    async def remove(self, interaction: discord.Interaction, user: discord.User) -> None:
        access: AccessList = interaction.client.access
        if access.is_owner(user.id):
            msg = "That's the bot's owner, who always has access."
        elif access.remove(user.id):
            msg = f"{user.mention} can no longer use the bot."
        else:
            msg = f"{user.mention} wasn't on the list."
        await interaction.response.send_message(msg, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="ping", description="Ping everyone who can use the bot")
    @app_commands.describe(message="What to tell them, e.g. about a new command",
                           where="Here in this channel (default), or as a DM to each of them")
    @app_commands.choices(where=[app_commands.Choice(name="Here", value="here"),
                                 app_commands.Choice(name="DM each of them", value="dm")])
    async def ping(self, interaction: discord.Interaction, message: str | None = None, where: str = "here") -> None:
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        ids = list(bot.access.users)
        if not ids:
            await interaction.response.send_message("Nobody else has access yet. Add people with `/access add`.", ephemeral=True)
            return
        text = (message or "").strip()
        if where == "dm":
            await interaction.response.defer(ephemeral=True, thinking=True)
            body = (text or f"{interaction.user.display_name} pinged everyone who can use this bot.")[:1900]
            failed = []
            for uid in ids:
                try:
                    user = bot.get_user(uid) or await bot.fetch_user(uid)
                    await user.send(body)
                except discord.HTTPException:
                    failed.append(uid)
            msg = f"Sent a DM to {len(ids) - len(failed)} of {len(ids)} people."
            if failed:
                msg += " I couldn't reach (DMs closed?): " + " ".join(f"<@{u}>" for u in failed)
            await interaction.followup.send(msg[:2000], ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
            return
        chunks = ping_messages(ids, text)
        allowed = discord.AllowedMentions(users=True, everyone=False, roles=False)
        await interaction.response.send_message(chunks[0], allowed_mentions=allowed)
        for chunk in chunks[1:]:
            await interaction.followup.send(chunk, allowed_mentions=allowed)

    @app_commands.command(name="ping-server", description="Ping everyone with access who is a member of this server")
    @app_commands.describe(message="What to tell them")
    async def ping_server(self, interaction: discord.Interaction, message: str | None = None) -> None:
        bot: HoyoBot = interaction.client  # type: ignore[assignment]
        if interaction.guild_id is None:
            await interaction.response.send_message("Use this in a server; `/access ping` reaches everyone anywhere.",
                                                    ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        found = await members_here(bot, interaction)
        if found is None:
            await interaction.followup.send(NOT_IN_SERVER, ephemeral=True)
            return
        ids, skipped = found
        if not ids:
            await interaction.followup.send("Nobody on the access list is a member of this server, so I tagged no one.",
                                            ephemeral=True)
            return
        text = (message or "").strip() or f"{interaction.user.display_name} pinged everyone here who can use this bot."
        summary = f"Tagged {len(ids)} {'person' if len(ids) == 1 else 'people'} with access in this server."
        if skipped:
            summary += f" Skipped {skipped} on the access list who aren't members here."
        await interaction.followup.send(summary, ephemeral=True)
        for chunk in ping_messages(ids, text):
            await interaction.followup.send(chunk, allowed_mentions=PING)

    @app_commands.command(name="list", description="Show who can use the bot")
    async def list_(self, interaction: discord.Interaction) -> None:
        users = interaction.client.access.users
        lines = [f"• <@{uid}> ({name}, ID {uid})" for uid, name in users.items()]
        msg = "Besides you, these people can use the bot:\n" + "\n".join(lines) if lines else (
            "Only you can use the bot right now. Add people with `/access add`."
        )
        await interaction.response.send_message(msg[:2000], ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


async def _channel(bot, channel_id: int):
    return bot.get_channel(channel_id) or await bot.fetch_channel(channel_id)


async def lock_bet(bot, guild_id: int, title: str) -> None:
    """Locks a bet at its closing time: posts everyone's answer in its channel (without pinging them again) and keeps
    the bet, locked, until the owner names the winners with /bet-close. A bet in a server the bot isn't a member of,
    or whose channel is gone or closed to the bot, is locked without a post (the answers then come with /bet-close);
    other errors retry on the next run."""
    bet = bot.bets.get(guild_id, title)
    if bet is None or bet.locked:
        return
    if not bet.member:  # made through the owner's account in a server without the bot: nowhere to post, so the
        # answers come with /bet-close
        bot.bets.lock(guild_id, bet.title, posted=False)
        return
    try:
        channel = await _channel(bot, bet.channel)
        for chunk in bets.locked_post(bet):
            await channel.send(chunk, allowed_mentions=discord.AllowedMentions.none())
    except (discord.NotFound, discord.Forbidden) as exc:
        log.warning("Couldn't post the locked bet in channel %s of server %s: %s", bet.channel, guild_id, exc)
        bot.bets.lock(guild_id, bet.title, posted=False)
        return
    except discord.HTTPException as exc:
        log.warning("Couldn't post the locked bet in server %s yet, trying again soon: %s", guild_id, exc)
        return
    bot.bets.lock(guild_id, bet.title, posted=True)


async def members_here(bot, interaction: discord.Interaction) -> tuple[list[int], int] | None:
    """The access list's people who are members of this server (the owners left out), checked one by one over REST,
    and how many aren't; None when the bot itself isn't a member of the server."""
    try:
        guild = await bot.fetch_guild(interaction.guild_id)
    except discord.HTTPException:
        return None
    return await bets.server_members(guild, list(bot.access.users), skip=bot.access.owners)


NOT_IN_SERVER = ("I'm not a member of this server (the bot was only added to your account), so I can't see who's"
                 " here. Use `/access ping` to tag everyone with access instead, or invite the bot to the server.")
BET_OWNER_ONLY = "Only the bot's owner can make and end bets."
PING = discord.AllowedMentions(users=True, everyone=False, roles=False)


@app_commands.command(name="bet-create", description="Start a bet for everyone with access in this server (owner only)")
@app_commands.describe(title="What the bet is about", description="Details, rules, what can be answered",
                       closes="When answers lock: 2d, 5h, 1d 12h, 30m, or a date like 2026-12-14 20:00 or 14.12. 20:00")
@app_commands.allowed_installs(guilds=True, users=True)
@app_commands.allowed_contexts(guilds=True, dms=False, private_channels=False)
async def bet_create_command(interaction: discord.Interaction, title: app_commands.Range[str, 1, bets.MAX_TITLE],
                             description: app_commands.Range[str, 1, bets.MAX_DESCRIPTION], closes: str) -> None:
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    if not bot.access.is_owner(interaction.user.id):
        await interaction.response.send_message(BET_OWNER_ONLY, ephemeral=True)
        return
    if interaction.guild_id is None:
        await interaction.response.send_message("Use this in a server.", ephemeral=True)
        return
    now = dt.datetime.now(dt.timezone.utc)
    zone_name = bot.timezones.get(interaction.user.id)
    tz = timezones.zone(zone_name) if zone_name else None
    try:
        bot.bets.check_new(interaction.guild_id, title)
        when = bets.parse_closes(closes, now, tz)
    except bets.BetError as exc:
        await interaction.response.send_message(str(exc), ephemeral=True)
        return
    draft = bets.Bet(bets.clean(title)[:bets.MAX_TITLE], description.strip()[:bets.MAX_DESCRIPTION],
                     int(when.timestamp()), interaction.channel_id, interaction.user.id, int(now.timestamp()))
    date_note = (f" (I read your date in {zone_name or 'Europe server time (UTC+1)'}; set yours with `/timezone`.)"
                 if parse_is_date(closes) else "")
    if not bot_in_server(interaction):
        await _create_without_bot(bot, interaction, draft, when, now, date_note)
        return
    await interaction.response.defer(ephemeral=True, thinking=True)
    found = await members_here(bot, interaction)
    if found is None:
        await interaction.followup.send("I couldn't check who's in this server just now. Try again in a moment.",
                                        ephemeral=True)
        return
    ids, skipped = found
    chunks = ping_messages(ids, bets.announcement(draft)) if ids else [bets.announcement(draft)]
    try:
        channel = await _channel(bot, interaction.channel_id)
        for chunk in chunks[:-1]:
            await channel.send(chunk, allowed_mentions=PING)
        await channel.send(chunks[-1], embed=bets.announcement_embed(draft, interaction.user.display_name),
                           allowed_mentions=PING)
    except discord.HTTPException as exc:
        log.info("Can't post a bet in channel %s: %s", interaction.channel_id, exc)
        await interaction.followup.send("I can't post in this channel. Let the bot's role **View Channel**, **Send"
                                        " Messages** and **Embed Links** here, then try again.", ephemeral=True)
        return
    try:
        bot.bets.create(interaction.guild_id, interaction.channel_id, interaction.user.id, draft.title,
                        draft.description, when, now)
    except bets.BetError as exc:
        await interaction.followup.send(str(exc), ephemeral=True)
        return
    text = f"Bet posted. Answers lock {bets.stamp(draft.closes)}. Tagged {len(ids)} {'person' if len(ids) == 1 else 'people'}"
    text += f" with access; {skipped} on the access list aren't in this server." if skipped else " with access."
    text += f" When it's decided, announce the winners with `/bet-close title:{draft.title} winners:@...`."
    await interaction.followup.send(text + date_note, ephemeral=True)


def bot_in_server(interaction: discord.Interaction) -> bool:
    """Whether the bot itself is a member of the interaction's server. The bot has no guilds intent, so its server
    list is empty; Discord instead says which installs authorized the command, and a server install means the bot is
    in it. False when the command came only through the user's own account (User Install)."""
    return interaction.is_guild_integration()


async def _post_public(interaction: discord.Interaction, chunks: list[str], embed: discord.Embed | None = None,
                       mentions=None) -> None:
    """Public messages as the interaction's response and followups, which also work in a server the bot isn't a
    member of (User Install). mentions(chunk) gives each message's allowed mentions. If a server turns off public
    replies from external apps, Discord shows a User Install's replies only to the person who used the command."""
    mentions = mentions or (lambda chunk: NONE)
    for i, chunk in enumerate(chunks):
        extra = {"embed": embed} if embed is not None and i == len(chunks) - 1 else {}
        if i == 0:
            await interaction.response.send_message(chunk, allowed_mentions=mentions(chunk), **extra)
        else:
            await interaction.followup.send(chunk, allowed_mentions=mentions(chunk), **extra)


async def _create_without_bot(bot, interaction: discord.Interaction, draft: bets.Bet, when: dt.datetime,
                              now: dt.datetime, date_note: str) -> None:
    """/bet-create in a server the bot isn't a member of: who's here can't be checked, so everyone with access is
    tagged, the bet is announced as the command's own reply, and at the closing time the answers only lock (the bot
    can't post there by itself), so /bet-close shows them all."""
    ids = [uid for uid in bot.access.users if not bot.access.is_owner(uid)]
    chunks = ping_messages(ids, bets.announcement(draft)) if ids else [bets.announcement(draft)]
    draft.member = False
    try:
        await _post_public(interaction, chunks, bets.announcement_embed(draft, interaction.user.display_name),
                           lambda chunk: PING)
    except discord.HTTPException as exc:
        log.info("Couldn't post a bet in channel %s: %s", interaction.channel_id, exc)
        return
    try:
        bot.bets.create(interaction.guild_id, interaction.channel_id, interaction.user.id, draft.title,
                        draft.description, when, now, member=False)
    except bets.BetError as exc:
        await interaction.followup.send(str(exc), ephemeral=True)
        return
    people = f"{len(ids)} {'person' if len(ids) == 1 else 'people'}"
    text = (f"Bet posted. Answers lock {bets.stamp(draft.closes)}. I'm not a member of this server, so I can't see"
            f" who's here: I tagged everyone with access ({people}). I also can't post here by myself, so the answers"
            " won't be posted automatically when they lock; they'll be shown when you announce the winners with"
            f" `/bet-close title:{draft.title} winners:@...`.")
    await interaction.followup.send(text + date_note, ephemeral=True)


def parse_is_date(closes: str) -> bool:
    """Whether the closing time was typed as a date or clock time (read in a time zone) rather than a duration."""
    return bets.parse_duration(" ".join(closes.split())) is None


NONE = discord.AllowedMentions.none()


def _bet_choices(bot, interaction: discord.Interaction, current: str, open_only: bool) -> list[app_commands.Choice]:
    """The server's bets whose title contains what was typed, for a title option's autocomplete."""
    if interaction.guild_id is None:
        return []
    now = dt.datetime.now(dt.timezone.utc)
    choices = []
    for bet in bot.bets.suggest(interaction.guild_id, current, now, open_only=open_only):
        name = bet.title if bet.is_open(now) else f"{bet.title} (locked)"
        if len(name) > 100:
            name = bet.title[:99] + "\N{HORIZONTAL ELLIPSIS}"
        choices.append(app_commands.Choice(name=name, value=bet.title[:bets.CHOICE_LIMIT]))
    return choices


async def open_bet_autocomplete(interaction: discord.Interaction, current: str):
    return _bet_choices(interaction.client, interaction, current, open_only=True)


async def any_bet_autocomplete(interaction: discord.Interaction, current: str):
    return _bet_choices(interaction.client, interaction, current, open_only=False)


def no_bet(title: str) -> str:
    return f"No bet called \"{bets.clean(title)[:bets.MAX_TITLE]}\" in this server. Use `/bet-info` to see the bets."


async def _send_chunks(interaction: discord.Interaction, chunks: list[str]) -> None:
    """An ephemeral answer in one or more messages, pinging nobody."""
    await interaction.response.send_message(chunks[0], ephemeral=True, allowed_mentions=NONE)
    for chunk in chunks[1:]:
        await interaction.followup.send(chunk, ephemeral=True, allowed_mentions=NONE)


@app_commands.command(name="bet", description="Join a bet, or change your answer by betting again")
@app_commands.describe(title="Which bet (the open bets of this server)",
                       answer="Your answer. Betting again replaces it until the answers lock")
@app_commands.autocomplete(title=open_bet_autocomplete)
@app_commands.allowed_installs(guilds=True, users=True)
@app_commands.allowed_contexts(guilds=True, dms=False, private_channels=False)
async def bet_command(interaction: discord.Interaction, title: str,
                      answer: app_commands.Range[str, 1, bets.MAX_ANSWER]) -> None:
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    if interaction.guild_id is None:
        await interaction.response.send_message("Use this in a server.", ephemeral=True)
        return
    now = dt.datetime.now(dt.timezone.utc)
    try:
        bet, previous = bot.bets.answer(interaction.guild_id, title, interaction.user.id, answer, now,
                                        is_owner=bot.access.is_owner(interaction.user.id))
    except bets.BetError as exc:
        await interaction.response.send_message(str(exc), ephemeral=True, allowed_mentions=NONE)
        return
    new = bet.answers[str(interaction.user.id)]
    if previous is None:
        text = f"Saved your answer for **{bet.title}**: {new}"
    elif previous == new:
        text = f"Your answer for **{bet.title}** is still: {new}"
    else:
        text = f"Changed your answer for **{bet.title}** from \"{previous}\" to \"{new}\"."
    text += (f"\nAnswers lock {bets.stamp(bet.closes)}. Until then you can change it with `/bet title:{bet.title}"
             " answer:...` again.")
    await interaction.response.send_message(text, ephemeral=True, allowed_mentions=NONE)


@app_commands.command(name="bet-info", description="List this server's bets, or show one bet with everyone's answers")
@app_commands.describe(title="A bet to show with its description and everyone's answers; leave empty to list all bets")
@app_commands.autocomplete(title=any_bet_autocomplete)
@app_commands.allowed_installs(guilds=True, users=True)
@app_commands.allowed_contexts(guilds=True, dms=False, private_channels=False)
async def bet_info_command(interaction: discord.Interaction, title: str | None = None) -> None:
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    if interaction.guild_id is None:
        await interaction.response.send_message("Use this in a server.", ephemeral=True)
        return
    now = dt.datetime.now(dt.timezone.utc)
    if not bets.clean(title):
        await _send_chunks(interaction, bets.info_list(bot.bets.all(interaction.guild_id), now))
        return
    bet = bot.bets.get(interaction.guild_id, title)
    if bet is None:
        await interaction.response.send_message(no_bet(title), ephemeral=True, allowed_mentions=NONE)
        return
    made_it = bot.access.is_owner(interaction.user.id) or interaction.user.id == bet.creator
    await _send_chunks(interaction, bets.info_detail(bet, now, interaction.user.id, made_it))


@app_commands.command(name="bet-close", description="Announce the winners of a bet and end it (owner only)")
@app_commands.describe(title="Which bet", winners="Who won: @mention them, as many as you like (they must have joined)")
@app_commands.autocomplete(title=any_bet_autocomplete)
@app_commands.allowed_installs(guilds=True, users=True)
@app_commands.allowed_contexts(guilds=True, dms=False, private_channels=False)
async def bet_close_command(interaction: discord.Interaction, title: str, winners: str) -> None:
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    if not bot.access.is_owner(interaction.user.id):
        await interaction.response.send_message(BET_OWNER_ONLY, ephemeral=True)
        return
    bet = bot.bets.get(interaction.guild_id, title) if interaction.guild_id else None
    if bet is None:
        await interaction.response.send_message(no_bet(title), ephemeral=True, allowed_mentions=NONE)
        return
    named = bets.parse_mentions(winners)
    if not named:
        await interaction.response.send_message(
            f"Mention the winners with @, e.g. `/bet-close title:{bet.title} winners:@name @name`", ephemeral=True,
            allowed_mentions=NONE)
        return
    try:
        chosen = bets.winner_ids(bet, named)
    except bets.BetError as exc:
        await interaction.response.send_message(str(exc), ephemeral=True, allowed_mentions=NONE)
        return
    was_open = not bet.locked
    bot.bets.lock(interaction.guild_id, bet.title)  # no answer can come in while the result is posted
    chunks = bets.closed_post(bet, chosen)
    pinged: set[int] = set()

    def mentions(chunk: str):  # each winner is pinged once, where the winners line names them (the first message,
        # unless there are so many that the line carries on); nobody else is pinged
        ping = [u for u in chosen if u not in pinged and f"<@{u}>" in chunk]
        pinged.update(ping)
        return discord.AllowedMentions(users=[discord.Object(u) for u in ping], everyone=False, roles=False,
                                       replied_user=False) if ping else NONE

    # The result is the command's own reply, so it also works in a server the bot isn't a member of.
    try:
        await _post_public(interaction, chunks, mentions=mentions)
    except discord.HTTPException as exc:
        log.warning("Couldn't post the closed bet %r: %s", bet.title, exc)
        if not interaction.response.is_done():
            return  # nothing went out; the bet stays locked and /bet-close again posts it
    bot.bets.remove(interaction.guild_id, bet.title)
    names = ", ".join(f"<@{u}>" for u in chosen)
    text = f"Closed **{bet.title}** and announced {'the winner' if len(chosen) == 1 else 'the winners'}: {names}."
    if len(text) > 1800:
        text = f"Closed **{bet.title}** and announced the {len(chosen)} winners."
    if was_open:
        text += " Its answers were still open, so I locked them first."
    await interaction.followup.send(text, ephemeral=True, allowed_mentions=NONE)


@app_commands.command(name="bet-cancel", description="Call off a bet without a winner (owner only)")
@app_commands.describe(title="Which bet")
@app_commands.autocomplete(title=any_bet_autocomplete)
@app_commands.allowed_installs(guilds=True, users=True)
@app_commands.allowed_contexts(guilds=True, dms=False, private_channels=False)
async def bet_cancel_command(interaction: discord.Interaction, title: str) -> None:
    bot: HoyoBot = interaction.client  # type: ignore[assignment]
    if not bot.access.is_owner(interaction.user.id):
        await interaction.response.send_message(BET_OWNER_ONLY, ephemeral=True)
        return
    bet = bot.bets.remove(interaction.guild_id, title) if interaction.guild_id else None
    if bet is None:
        await interaction.response.send_message(no_bet(title), ephemeral=True, allowed_mentions=NONE)
        return
    # The command's own reply, so it also works in a server the bot isn't a member of.
    await interaction.response.send_message(f"**Bet cancelled: {bet.title}**\nThe bet was called off without a"
                                            " winner.", allowed_mentions=NONE)


def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise SystemExit("Set the DISCORD_TOKEN environment variable to your bot token.")
    HoyoBot().run(token, log_handler=None)


if __name__ == "__main__":
    run()
