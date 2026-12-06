"""Small Enka.Network client with a per-UID cache that honours the API's ttl."""

from __future__ import annotations

import asyncio
import logging
import time

import aiohttp

from .assets import Assets
from .games import genshin, starrail, zenless
from .models import PlayerProfile

log = logging.getLogger("hoyo-bot")

API = "https://enka.network/api/"
ENDPOINTS = {
    "genshin": "uid/{uid}",
    "hsr": "hsr/uid/{uid}",
    "zzz": "zzz/uid/{uid}",
}
PARSERS = {
    "genshin": genshin.parse_profile,
    "hsr": starrail.parse_profile,
    "zzz": zenless.parse_profile,
}
ERRORS = {
    400: "That UID doesn't look right. Check it and try again.",
    404: "No player with that UID exists.",
    424: "The game is under maintenance or just updated. Try again later.",
    429: "Enka.Network is rate-limiting requests right now. Try again in a minute.",
    500: "Enka.Network had a server error. Try again later.",
    503: "Enka.Network is down right now. Try again later.",
}


class EnkaError(Exception):
    """Raised with a message that is safe to show to Discord users."""


# How long a showcase is kept to fall back on when Enka.Network can't be read (timeouts, rate limits, maintenance).
KEEP_SECONDS = 6 * 3600


class EnkaClient:
    def __init__(self, session: aiohttp.ClientSession, assets: Assets):
        self.session = session
        self.assets = assets
        self._cache: dict[tuple[str, str], tuple[float, PlayerProfile]] = {}
        self._locks: dict[tuple[str, str], asyncio.Lock] = {}
        self._last: dict[tuple[str, str], tuple[float, dict]] = {}  # the last good response per UID: (when, data)

    async def fetch(self, game: str, uid: str) -> PlayerProfile:
        key = (game, uid)
        cached = self._cache.get(key)
        if cached and cached[0] > time.monotonic():
            return cached[1]

        # One request per UID at a time: autocomplete and the command itself
        # often ask for the same profile within the same second.
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            cached = self._cache.get(key)
            if cached and cached[0] > time.monotonic():
                return cached[1]
            data = await self._get(ENDPOINTS[game].format(uid=uid))
            profile = self._parse(game, uid, data)
            self._cache[key] = (time.monotonic() + max(profile.ttl, 30), profile)
            self._last[key] = (time.monotonic(), data)
            self._prune()
            return profile

    def _parse(self, game: str, uid: str, data: dict) -> PlayerProfile:
        profile = PARSERS[game](self.assets, uid, data)
        profile.player = data.get("playerInfo") or data.get("detailInfo") or data.get("PlayerInfo") or {}
        return profile

    def last_known(self, game: str, uid: str) -> tuple[PlayerProfile, float] | None:
        """The last showcase Enka.Network gave for this UID (up to KEEP_SECONDS old), read again with the current
        game data, and how many seconds old it is. For when Enka can't be read just now, or after the game data
        learned new characters."""
        entry = self._last.get((game, uid))
        if not entry or time.monotonic() - entry[0] > KEEP_SECONDS:
            return None
        try:
            profile = self._parse(game, uid, entry[1])
        except Exception:
            log.exception("Could not read the saved %s showcase of %s again", game, uid)
            return None
        expires = self._cache.get((game, uid), (0.0, None))[0]
        if expires > time.monotonic():  # still fresh: later lookups get the re-read one too
            self._cache[(game, uid)] = (expires, profile)
        return profile, time.monotonic() - entry[0]

    def cached(self, game: str, uid: str) -> PlayerProfile | None:
        entry = self._cache.get((game, uid))
        return entry[1] if entry else None

    async def _get(self, path: str) -> dict:
        try:
            async with self.session.get(API + path, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                if resp.status != 200:
                    raise EnkaError(ERRORS.get(resp.status, f"Enka.Network returned an error ({resp.status})."))
                return await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            raise EnkaError("Couldn't reach Enka.Network. Try again in a moment.") from exc

    def _prune(self) -> None:
        now = time.monotonic()
        for key in [k for k, (expires, _) in self._cache.items() if expires < now]:
            self._cache.pop(key, None)
            if key not in self._last:
                self._locks.pop(key, None)
        for key in [k for k, (saved, _) in self._last.items() if now - saved > KEEP_SECONDS]:
            self._last.pop(key, None)
            if key not in self._cache:
                self._locks.pop(key, None)
