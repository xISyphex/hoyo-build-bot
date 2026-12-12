# Hoyo Build Bot

A Discord bot that shows a character's stats and build from a player's UID, for
**Genshin Impact**, **Honkai: Star Rail** and **Zenless Zone Zero**.

```
/genshin character:Ayaka uid:618285856
/hsr     character:Seele uid:800069903
/zzz     character:Anby uid:1300003409
```

Claim your own UID once per game with `/genshin-claim`, `/hsr-claim` or
`/zzz-claim`, and then `/hsr character:Seele` shows your own Seele without a UID.
Each person has one claimed UID per game; claiming again replaces it. A UID typed
into the lookup still wins over the claimed one. Claims are saved to
`claims.json` in the cache folder, so they survive restarts and updates.

The reply is just the build card image: the character art, constellations /
eidolons / mindscapes, final stats, every artifact / relic / drive disc with its
substats (a dot per upgrade), the weapon / light cone / W-Engine, the Crit Value
(CRIT DMG + CRIT Rate × 2 over all gear) and the server and UID.

Substats the character wants are highlighted, with their rolls (first roll
included) added up per piece and in total ("Effective subs"). Characters that
don't want both crit stats show the gear total of their main stat instead of
Crit Value, e.g. Speed Value. Star Rail's and ZZZ's lists are the game's own
recommendations, read daily from Hakushin (static.nanoka.cc); Genshin's come
from HoYoLAB and are picked up when the bot reads HoYoLAB character details
(daily for the HOYOLAB_COOKIES account), so Genshin characters nobody's
HoYoLAB has shown yet get no count. Saved in `effective_stats.json`.
A dropdown under it switches to the player's other showcased characters, next to
a link to the profile on Enka.Network.

Card pictures are downloaded once, shrunk and kept in `images/` inside the cache
folder. If a card can't be drawn, the bot falls back to an all-text reply whose
gear pictures are uploaded once as the bot's own application emojis (under
**Emojis** on the bot's page in the Discord Developer Portal). The card uses the
Rajdhani font, bundled in `bot/fonts/` under the SIL Open Font License.

The bot is private: only its owner (the account that owns the app in the Discord
Developer Portal, or its team) and the people the owner adds can use it. The
owner manages the list from Discord with `/access add user:@someone`,
`/access remove user:@someone` and `/access list`; `/access ping` tags everyone
on the list, `/access ping-server` only those who are members of the current
server (checked one by one, so no members intent is needed). Everyone else gets a short
"This bot is private" reply that only they can see. The list is saved to
`access.json` in the cache folder (override with `ACCESS_FILE`). Each person
can run 15 new lookups per hour (set `LOOKUPS_PER_HOUR` to change it); the
owner has no limit, and the dropdown and buttons on a card don't count.

Data comes from [Enka.Network](https://enka.network), which reads the player's
**in-game showcase**. Only characters on that showcase can be looked up, and the
player must have *Show Character Details* turned on in their profile.

## Setup

1. Create an application at <https://discord.com/developers/applications>, open
   **Bot**, and copy the token. No privileged intents are needed.
2. Invite it: **OAuth2 → URL Generator**, tick `bot` and `applications.commands`,
   permission *Send Messages* and *Embed Links*, then open the URL.
   To use the commands in servers without the bot too (and in DMs), open
   **Installation**, tick **User Install**, and add the app to your account with
   the install link shown there. Servers that block external apps show the
   reply only to you.
3. Run it (Python 3.10+):

   ```bash
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   export DISCORD_TOKEN=your-token-here
   export DEV_GUILD_ID=your-server-id   # optional: commands show up instantly in this server
   python -m bot
   ```

   Or with Docker:

   ```bash
   docker build -t hoyo-build-bot .
   docker run -d --restart unless-stopped -e DISCORD_TOKEN=your-token-here \
     -v hoyo-bot-data:/app/data hoyo-build-bot
   ```

To keep it online around the clock (free on Google Cloud, or $5/month on Railway), see [DEPLOY.md](DEPLOY.md).

Without `DEV_GUILD_ID`, commands are registered globally and can take up to an
hour to appear the first time.

| Variable | Required | Meaning |
| --- | --- | --- |
| `DISCORD_TOKEN` | yes | Bot token. Keep it out of git. |
| `DEV_GUILD_ID` | no | Server ID for instant command registration while testing. |
| `CACHE_DIR` | no | Where game data is cached (default `data`). |
| `ENKA_USER_AGENT` | no | User-Agent sent to Enka.Network. |
| `CLAIMS_FILE` | no | Where claimed UIDs are saved (default `claims.json` in `CACHE_DIR`). |
| `BETS_FILE` | no | Where running bets are saved (default `bets.json` in `CACHE_DIR`). |
| `SCOLD_FILE` | no | Where `/scold-enable` and `/hsr-mvp` are saved (default `scold.json` in `CACHE_DIR`). |
| `HOYOLAB_LINKS_FILE` | no | Where `/hoyolab link` logins are saved, encrypted (default `hoyolab_links.json` in `CACHE_DIR`). |
| `HOYOLAB_KEY_FILE` | no | The key for that file, made on first use (default `.hoyolab.key` in the bot's folder, outside `CACHE_DIR`). Without it the links can't be read and people link again. |
| `HOYOLAB_LINKS_KEY` | no | The key itself instead of a key file (for Docker, where the bot's folder is rebuilt). |
| `HOYOLAB_COOKIES` | no | `ltuid_v2=...; ltoken_v2=...` from a HoYoLAB login. Turns on characters that aren't on the showcase (see below). Keep it out of git. |
| `WEB_BASE_URL` | no | Public `https://` address of the optimizer website (see below). Unset: no website. |
| `WEB_HOST` | no | Address the website listens on (default `127.0.0.1`). |
| `WEB_PORT` | no | Port the website listens on (default `8080`). |

## Relic optimizer (/hsr-optimize)

`/hsr-optimize` opens the relic optimizer website: a private link (2 hours, only the
newest one works) to a page served by the bot itself. There you pick any Star Rail
character with their level, traces, eidolons and light cone (or the best one worn on
the account), a team of three with their eidolons, light cones and sets, the sets to
search, and the conditional effects; the page then searches every combination of the
account's relics for the most damage, with progress and a Cancel button. HoYoLAB and
the showcase only show worn relics, so **Import relics** takes the whole inventory as
the Kelz v4 file the Fribbels optimizer's relic scanner exports (kept in memory for
the link's lifetime). The damage engine in `bot/calc/` is a port of
[Fribbels' HSR optimizer](https://github.com/fribbels/hsr-optimizer) (MIT, see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)); characters not ported yet are
estimated from their ability texts and marked "approximate".

The website is on only when `WEB_BASE_URL` is set; [DEPLOY.md](DEPLOY.md#optimizer-website-optional)
shows how to publish it with Tailscale Funnel. Without it, `/hsr-optimize` answers in
Discord with a card: the character's best relics of two sets among the ones the
account's characters wear. `python -m bot.web.dev` serves the page with a made-up
account for working on it.

## Battle records

`/genshin-records` draws a player's endgame runs from HoYoLAB as one
picture. `modes` picks which ones and in what order (empty means all):
`abyss theater stygian`. Star Rail and ZZZ have a command per mode instead of
`/hsr-records` and `/zzz-records`: `/hsr-moc` (Memory of Chaos), `/hsr-pf`
(Pure Fiction), `/hsr-apoc` (Apocalyptic Shadow), `/hsr-aa` (Anomaly
Arbitration), `/zzz-sd` (Shiyu Defense) and `/zzz-da` (Deadly Assault). Each
node or battle shows its enemies with their level and HP (Shiyu Defense: every
kind of enemy in the battle in a row, over its boss; Deadly Assault: its boss),
from Hakushin's game data (see `bot/hsr_enemies.py` and `bot/zzz_enemies.py`),
how much that HP changed since the enemy last came in the same mode, and the
team under them. Each mode shows its score or stars and cycles (ZZZ also the
ranking percentile) and the teams
used; every portrait carries the
character's copies and their weapon's (E2S1, C0R1, M6P1). HoYoLAB's records
only carry the character's own copies, so the weapon's come from the player's
HoYoLAB character list or showcase, when one is available. Needs a HoYoLAB
login (the server's or the player's own `/hoyolab link`) and counts as a lookup.

## Scolding (/scold)

The owner keeps an MVP list of Star Rail characters with
`/hsr-mvp characters:Acheron, Castorice` (it replaces the whole list; empty
shows it) and picks who may use `/scold` with
`/scold-enable users:@someone @another text:shame on you`, each with their own
scold text. `/scold user:@someone` (empty means yourself) then checks that
person's Star Rail account, through their `/hoyolab link` (every character) or
else their `/hsr-claim` showcase, and Fairy tags them: "@someone shame on you
for not pulling Acheron and Castorice." `/scold-disable` and `/scold-list`
manage the list. Saved to `scold.json` in the cache folder (override with
`SCOLD_FILE`).

## Bets (/bet)

The owner starts a bet with
`/bet-create title:Who is the next 5-star? description:... closes:2d`. `closes`
takes a duration (`2d`, `5h`, `1d 12h`, `30m`) or a date (`2026-12-14 20:00`,
`14.12. 20:00`, read in the owner's `/timezone`, else Europe server time, UTC+1).
A server can have several bets at once; titles (up to 100 characters) must
differ among its running bets, case ignored. The bot tags everyone on the access
list who is a member of the server and posts the bet with its closing time as a
Discord timestamp (each person sees their own time and a countdown) and a short
guide to the bet commands. People answer with `/bet title:... answer:...`
(the title autocompletes from the server's open bets) and change it by betting
again; the owner can't join their own bet. `/bet-info` lists the server's bets
with their descriptions, when their answers lock and how many joined;
`/bet-info title:...` shows one bet with everyone's answers and your own. The
closing time locks the answers: the bot posts everyone's answer in the bet's
channel and the bet waits, locked, for the owner to announce the winners with
`/bet-close title:... winners:@someone @someone` (@mention one or as many as you
like; winners must have joined). That posts the winners and their answers, pings
only the winners, and ends the bet. `/bet-close` before the closing time locks
the answers right away. `/bet-cancel title:...` (owner) calls a bet off, open or
locked. Saved to `bets.json` in the cache folder (override with `BETS_FILE`), so
a restart keeps them; a bet whose closing time passed while the bot was off is
locked on start.

The bet commands also work in a server the bot isn't a member of, through the
owner's own account (User Install). There the bot can't see who's in the server,
so `/bet-create` tags everyone on the access list; the bet, the result and the
cancel notice are posted as the commands' own replies; and at the closing time
the answers only lock (the bot can't post there by itself), so `/bet-close`
shows everyone's answers with the winners. A server that turns off public
replies from external apps sees those replies only for the person who used the
command. `/access ping-server` does need the bot in the server; use
`/access ping` elsewhere.

## Characters off the showcase (HoYoLAB)

Enka only sees the 8 (Genshin) or 4 (Star Rail, ZZZ) characters on a player's
in-game showcase. With `HOYOLAB_COOKIES` set, a character that isn't there is
looked up in the player's HoYoLAB Battle Chronicle instead. This works only for
players whose Battle Chronicle is public, and one HoYoLAB account can look up
at most 30 different UIDs a day, so HoYoLAB is asked only when the showcase
doesn't have the character (results are kept for half an hour). Such cards say
"via HoYoLAB" in the corner. HoYoLAB may hide Star Rail relic stats from other
players; those cards show the light cone, relic sets and levels only.

HoYoLAB only shares full builds with the player themselves, so the server's
own login mostly helps its owner. Anyone can run `/hoyolab link` and paste
their own `ltuid_v2`, `ltoken_v2` and `ltmid_v2` cookies into a private form;
lookups of the UIDs on that HoYoLAB account then use their login and show every
character. `/hoyolab unlink` deletes it and `/hoyolab status` shows what's linked.

For a linked UID, `/genshin`, `/hsr` and `/zzz` use HoYoLAB first: the player's
own HoYoLAB data replaces the showcase's for every character it has (cards say
"via HoYoLAB"), and the showcase is only the fallback, for characters HoYoLAB
lacks or when HoYoLAB can't be read (an expired link is then mentioned under the
card). Unlinked UIDs, including ones read with `HOYOLAB_COOKIES`, still use the
showcase first: HoYoLAB can only add characters to it, never hide one. When
Enka.Network can't be read for a moment, the showcase it gave for that UID in the
last 6 hours is used (with a note), and a showcase character the game data
doesn't know yet (a new release) makes the bot download the game data again
(at most once an hour). `gear_from` keeps working on such cards.

The bot never removes a link by itself. A link stops working when HoYoLAB ends
the login its cookies belong to, for example when the person logs out of
hoyolab.com in that browser or HoYoLAB signs that session out, and the bot then
says the link has expired until they run `/hoyolab link` again. The bot can't
extend that: the only HoYoLAB token that can renew these cookies (`stoken_v2`)
isn't available on hoyolab.com. Copying the cookies from a private/incognito
window and closing it without logging out keeps them from ending with the
everyday browser session.

`python -m bot.hoyolab_check genshin|hsr|zzz UID` prints what HoYoLAB sends
for one player (no names or cookies), to check the setup on the server.

## How stats are computed

- **Genshin:** Enka sends the final stats directly.
- **Star Rail:** computed from Enka's `honker_meta.json` (character and light cone
  base stats, traces, relic main/sub stats, set bonuses, unconditional light cone
  passives), matching the in-game character screen.
- **ZZZ:** computed with the formulas in Enka's ZZZ docs. W-Engine and disc main
  stats use Enka's approximate formulas, which can be off by about 1. Panel
  stats that come from other stats are added last, as in-game: Armorer agents
  (Sunbringer, Claret) get 0.35% CRIT Rate per 1% CRIT DMG, and Ben's core skill
  adds a share of his DEF to his ATK.

Game data (names, base stats) is downloaded from Enka's
[API-docs store](https://github.com/EnkaNetwork/API-docs/tree/master/store) on
start and refreshed every 12 hours, so new characters work without a redeploy.
Profiles are cached for the `ttl` Enka returns, as Enka asks.

## Tests

```bash
python -m unittest discover tests
```

The tests parse hand-written API responses with the real game data (downloaded on
first run) and check the numbers against in-game values.

## Layout

```
bot/
  main.py        Discord client, slash commands, autocomplete, dropdown
  enka.py        Enka.Network HTTP client with ttl cache and error messages
  assets.py      Downloads and indexes Enka's game data files
  games/         One parser per game -> models.CharacterBuild
  card.py        Draws the build card image (Pillow)
  embeds.py      All-text fallback reply, used if the card can't be drawn
  matching.py    Forgiving name matching ("raiden", "hutao", typos)
  claims.py      Claimed UIDs per Discord user and game, saved as JSON
  scold.py       /scold's enabled people, MVP list and message, saved as JSON
  access.py      Who may use the bot (owner + /access list), saved as JSON
  bets.py        /bet-create, /bet, /bet-info, /bet-close: closing-time parsing, rules, saved as JSON
  set_emojis.py  Uploads gear piece pictures as emojis (text fallback)
  calc/          Star Rail damage engine (port of Fribbels' optimizer) and relic search
  web/           The optimizer website: page, JSON API, sessions, relic import
tests/           Parser tests with sample responses
```
