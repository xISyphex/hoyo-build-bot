"""The optimizer website (bot/web): sessions, the JSON API and the command's two modes. The account is the made-up
test fixture; nothing reaches Discord, Enka or HoYoLAB."""

from __future__ import annotations

import io
import json
import time
import unittest
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from bot import optimize, web
from bot.main import make_optimize_command, optimize_preselect, web_link_text
from bot.web import schema
from bot.web.dev import SAMPLE_SETS, sample_builds
from bot.web.sessions import SessionStore
from tests.test_parsers import load_assets


class Effective:
    """EffectiveStats without its file: no wanted stats, one recommended pair of sets for everyone."""

    updated = 1.0

    def __init__(self, relic: int, planar: int):
        self.sets = {False: [relic], True: [planar]}

    def wanted(self, build):
        return None

    def recommended_sets(self, character_id, planar):
        return self.sets[planar]


class Clock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now


class SessionStoreTest(unittest.TestCase):
    def test_lifecycle(self):
        clock = Clock()
        store = SessionStore(ttl=7200, clock=clock)
        first = store.create(1, "800000001", [])
        self.assertGreaterEqual(len(first.token), 40)
        self.assertIs(store.get(first.token), first)
        self.assertIsNone(store.get(first.token[:-1] + ("A" if first.token[-1] != "A" else "B")))
        self.assertIsNone(store.get(""))
        self.assertIsNone(store.get("x" * 500))
        # a new command replaces the old link; another user's session is untouched
        other = store.create(2, "800000002", [])
        second = store.create(1, "800000001", [], {"character": "1212"})
        self.assertIsNone(store.get(first.token))
        self.assertIs(store.get(second.token), second)
        self.assertIs(store.for_user(1), second)
        self.assertEqual(len(store), 2)
        # expiry after 2 hours
        clock.now += 7199
        self.assertIs(store.get(second.token), second)
        clock.now += 1
        self.assertIsNone(store.get(second.token))
        self.assertIsNone(store.get(other.token))
        self.assertEqual(len(store), 0)

    def test_rate_limit(self):
        session = SessionStore().create(1, "800000001", [])
        for i in range(20):
            self.assertIsNone(session.take_call(100.0 + i))
        self.assertAlmostEqual(session.take_call(130.0), 600 - 30)
        self.assertIsNone(session.take_call(700.0))  # the first call left the window


class ConfigTest(unittest.TestCase):
    def test_off_without_base_url(self):
        self.assertIsNone(web.config_from_env({}))
        self.assertIsNone(web.config_from_env({"WEB_BASE_URL": "  ", "WEB_PORT": "9000"}))

    def test_settings(self):
        config = web.config_from_env({"WEB_BASE_URL": "https://example.ts.net/", "WEB_PORT": "9000"})
        self.assertEqual(config, web.WebConfig("https://example.ts.net", "127.0.0.1", 9000))
        with self.assertRaises(ValueError):
            web.config_from_env({"WEB_BASE_URL": "example.ts.net"})


class CommandTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()

    def test_web_off_keeps_the_command(self):
        command = make_optimize_command()
        self.assertEqual([(p.name, p.required) for p in command.parameters],
                         [("character", True), ("relic_set", False), ("planar_set", False), ("speed", False), ("uid", False),
                          ("server", False), ("exclude", False)])
        self.assertIn("best relics", command.description)

    def test_web_on_needs_no_options(self):
        command = make_optimize_command(web_on=True)
        self.assertFalse(any(p.required for p in command.parameters))
        self.assertEqual({p.name for p in command.parameters},
                         {"character", "relic_set", "planar_set", "speed", "uid", "server", "exclude"})

    def test_guide_mentions_the_website_only_when_it_is_on(self):
        from bot.guide import guide_message

        for web_on in (False, True):
            embeds, _, _ = guide_message("Build Bot", 15, 123, page=0, web_on=web_on)
            field = next(f for e in embeds for f in e.fields if "/hsr-optimize" in f.value)
            self.assertLessEqual(len(field.value), 1024)  # Discord's limit for one field
            self.assertLessEqual(sum(len(e) for e in embeds), 6000)
            self.assertEqual("website" in field.value, web_on)
            self.assertEqual("Import relics" in field.value, web_on)

    def test_options_become_the_pages_preselection(self):
        _, builds = sample_builds(self.assets)
        chosen, unknown = optimize_preselect(self.assets, builds, "jingliu", "scholar lost", "rutilant", "on",
                                             "castorice, Nobody Here")
        ids = optimize.set_ids(self.assets)
        self.assertEqual(chosen, {"character": "1212", "relic_set": ids[SAMPLE_SETS[0]], "planar_set": ids[SAMPLE_SETS[1]],
                                  "speed": True, "exclude": ["1407"]})
        self.assertEqual(unknown, ["Nobody Here"])
        self.assertEqual(optimize_preselect(self.assets, builds, None, None, None, None, None), ({}, []))
        text = web_link_text("800000001", 8, False, ["Nobody Here"])
        self.assertIn("2 hours", text)
        self.assertIn("/hoyolab link", text)
        self.assertIn("Nobody Here", text)


class WebOffTest(unittest.IsolatedAsyncioTestCase):
    """Without WEB_BASE_URL the bot starts as before and /hsr-optimize answers in Discord, with a note."""

    async def test_bot_without_website(self):
        from unittest import mock

        from bot import main
        from bot.games import starrail

        env = {k: v for k, v in __import__("os").environ.items() if not k.startswith("WEB_")}
        with mock.patch.dict("os.environ", env, clear=True):
            bot = main.HoyoBot()
        self.assertIsNone(bot.web_config)
        self.assertIsNone(bot.web)
        with mock.patch.dict("os.environ", {**env, "WEB_BASE_URL": "example.ts.net"}, clear=True), \
                self.assertLogs("hoyo-bot", "ERROR"):
            self.assertIsNone(main.HoyoBot().web_config)  # a bad address turns the site off, not the bot

        bot.assets = load_assets()
        bot.cards = mock.Mock(render=mock.AsyncMock(return_value=b"png"))
        data = json.loads((Path(__file__).parent / "fixtures" / "hsr_live.json").read_text(encoding="utf-8"))
        profile = starrail.parse_profile(bot.assets, "800069903", data)
        profile.characters = sample_builds(bot.assets)[1]  # four of them wear the two sample sets
        interaction = mock.Mock(client=bot, user=mock.Mock(id=12345))
        interaction.response.send_message = mock.AsyncMock()
        interaction.response.defer = mock.AsyncMock()
        interaction.followup.send = mock.AsyncMock()
        bot.access.is_owner = lambda user_id: True
        command = make_optimize_command(web_on=bot.web is not None)
        with mock.patch.object(main, "hsr_characters", mock.AsyncMock(return_value=(profile, []))):
            await command.callback(interaction, character="Jingliu", relic_set=SAMPLE_SETS[0], planar_set=SAMPLE_SETS[1],
                                   uid="800069903")
        interaction.response.send_message.assert_not_called()
        content = interaction.followup.send.call_args.kwargs["content"]
        self.assertIn("**Jingliu**", content)
        self.assertTrue(content.endswith(main.WEB_OFF_NOTE))
        self.assertLessEqual(len(content), 2000)


class ApiTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = load_assets()
        cls.ids = optimize.set_ids(cls.assets)

    async def asyncSetUp(self):
        self.clock = Clock()
        effective = Effective(int(self.ids[SAMPLE_SETS[0]]), int(self.ids[SAMPLE_SETS[1]]))
        self.ctx = web.WebContext(self.assets, effective, None, SessionStore(clock=self.clock), "https://example.ts.net")
        self.uid, builds = sample_builds(self.assets)
        self.session = self.ctx.sessions.create(42, self.uid, builds)
        self.client = TestClient(TestServer(web.make_app(self.ctx)))
        await self.client.start_server()
        self.auth = {"Authorization": f"Bearer {self.session.token}"}

    async def asyncTearDown(self):
        await self.client.close()

    async def post(self, path, body, headers=None):
        data = body if isinstance(body, (bytes, str, io.BytesIO)) else json.dumps(body)
        return await self.client.post(f"/api/hsr/{path}", data=data, headers=self.auth if headers is None else headers)

    def test_link(self):
        self.assertEqual(self.ctx.link(self.session), f"https://example.ts.net/hsr/optimize#{self.session.token}")

    async def test_meta(self):
        resp = await self.client.get("/api/hsr/meta")
        self.assertEqual(resp.status, 200)
        meta = await resp.json()
        self.assertEqual(set(meta), {"version", "characters", "light_cones", "relic_sets", "planar_sets", "slots", "max_level"})
        jingliu = next(c for c in meta["characters"] if c["id"] == "1212")
        self.assertEqual((jingliu["name"], jingliu["rarity"], jingliu["path"], jingliu["element"], jingliu["max_level"]),
                         ("Jingliu", 5, "Destruction", "Ice", 80))
        self.assertTrue(jingliu["icon"].startswith("https://"))
        self.assertEqual([a["type"] for a in jingliu["abilities"]], ["Basic ATK", "Skill", "Ultimate", "Talent"])
        self.assertEqual({a["max_level"] for a in jingliu["abilities"]}, {6, 10})
        self.assertEqual(sum(t["kind"] == "major" for t in jingliu["traces"]), 3)
        self.assertTrue(all(t["stat"]["value"] > 0 for t in jingliu["traces"] if t["kind"] == "stat"))
        self.assertEqual(len(jingliu["eidolons"]), 6)
        self.assertEqual(jingliu["recommended"]["relic"], [self.ids[SAMPLE_SETS[0]]])
        self.assertTrue(all(c["path"] and c["icon"] for c in meta["light_cones"]))
        self.assertTrue(all(int(s["id"]) < 300 and "bonus_4pc" in s for s in meta["relic_sets"]))
        self.assertTrue(all(int(s["id"]) >= 300 and "bonus_4pc" not in s for s in meta["planar_sets"]))
        self.assertIn("max-age", resp.headers["Cache-Control"])
        again = await self.client.get("/api/hsr/meta", headers={"If-None-Match": resp.headers["ETag"]})
        self.assertEqual(again.status, 304)

    async def test_security_headers(self):
        for path in ("/api/hsr/meta", "/hsr/optimize", "/static/js/main.js", "/api/hsr/session", "/nothing"):
            resp = await self.client.get(path)
            with self.subTest(path=path):
                csp = resp.headers["Content-Security-Policy"]
                self.assertIn("frame-ancestors 'none'", csp)
                self.assertIn("https://enka.network", csp)
                self.assertEqual(resp.headers["X-Content-Type-Options"], "nosniff")
                self.assertEqual(resp.headers["Referrer-Policy"], "no-referrer")
                self.assertNotIn("Access-Control-Allow-Origin", resp.headers)
        page = await self.client.get("/hsr/optimize")
        self.assertEqual(page.status, 200)
        self.assertIn("/static/js/main.js", await page.text())
        self.assertEqual((await self.client.get("/static/fonts/Rajdhani-Bold.ttf")).status, 200)
        self.assertEqual((await self.client.get("/static/fonts/Rubik-Variable.ttf")).status, 404)
        self.assertEqual((await self.client.get("/static/../web/app.py")).status, 404)

    async def test_auth_failures(self):
        cases = [({}, "missing token"), ({"Authorization": "Basic abc"}, "missing token"),
                 ({"Authorization": "Bearer nope"}, "session expired")]
        for headers, message in cases:
            for method, path in (("GET", "session"), ("POST", "optimize"), ("POST", "relics/import")):
                with self.subTest(headers=headers, path=path):
                    resp = await self.client.request(method, f"/api/hsr/{path}", headers=headers, data="{}")
                    self.assertEqual(resp.status, 401)
                    self.assertEqual((await resp.json())["error"], message)
        self.clock.now += 2 * 3600
        resp = await self.client.get("/api/hsr/session", headers=self.auth)
        self.assertEqual(resp.status, 401)
        self.assertIn("/hsr-optimize", (await resp.json())["hint"])

    async def test_unknown_routes_are_json(self):
        resp = await self.client.get("/api/hsr/nothing")
        self.assertEqual((resp.status, await resp.json()), (404, {"error": "not found"}))
        resp = await self.client.delete("/api/hsr/meta")
        self.assertEqual((resp.status, await resp.json()), (405, {"error": "method not allowed"}))

    async def test_session(self):
        resp = await self.client.get("/api/hsr/session", headers=self.auth)
        self.assertEqual(resp.status, 200)
        data = await resp.json()
        self.assertEqual(set(data), {"player", "expires_at", "preselect", "characters", "relics", "import"})
        self.assertEqual(data["player"], {"uid": self.uid})
        self.assertEqual(len(data["characters"]), 8)
        self.assertEqual(len(data["relics"]), 48)
        castorice = next(c for c in data["characters"] if c["id"] == "1407")
        self.assertEqual((castorice["level"], castorice["eidolon"], castorice["ascension"]), (80, 2, 6))
        self.assertEqual(castorice["light_cone"]["name"], "Make Farewells More Beautiful")
        self.assertEqual(castorice["abilities"]["1407002"], 10)
        self.assertIn("1407101", castorice["traces"])
        self.assertEqual(len(castorice["relics"]), 6)
        relic = next(r for r in data["relics"] if r["id"] == castorice["relics"][0])
        self.assertEqual(set(relic), {"id", "set_id", "set_name", "slot", "rarity", "level", "main", "subs", "icon", "owner",
                                      "owner_name", "readable", "source"})
        self.assertEqual((relic["owner"], relic["slot"], relic["set_id"]), ("1407", "Head", self.ids[SAMPLE_SETS[0]]))
        self.assertEqual(set(relic["subs"][0]), {"name", "value", "rolls"})
        self.assertEqual(len({r["id"] for r in data["relics"]}), 48)
        again = await (await self.client.get("/api/hsr/session", headers=self.auth)).json()
        self.assertEqual([r["id"] for r in again["relics"]], [r["id"] for r in data["relics"]])  # stable

    def config(self, **options):
        return {"character": {"id": "1212", "level": 80, "ascension": 6, "eidolon": 0, "abilities": {"1212002": 10},
                              "traces": ["1212101"], "light_cone": {"id": "23014", "level": 80, "rank": 1}},
                "teammates": [{"id": "1306", "eidolon": 0, "light_cone": None, "relic_set": None, "planar_set": None}],
                "options": {"relic_set": self.ids[SAMPLE_SETS[0]], "planar_set": self.ids[SAMPLE_SETS[1]], "speed": None,
                            "exclude": [], **options}}

    async def optimize(self, body) -> dict:
        resp = await self.post("optimize", body)
        self.assertEqual(resp.status, 200, await resp.text())
        return await resp.json()

    async def test_optimize_round_trip(self):
        result = await self.optimize(self.config(exclude=["1407"]))
        self.assertEqual({k: result["character"][k] for k in ("id", "name", "source", "eidolon", "level")},
                         {"id": "1212", "name": "Jingliu", "source": "enka", "eidolon": 0, "level": 80})
        self.assertEqual([r["slot"] for r in result["relics"]], ["Head", "Hands", "Body", "Feet", "Planar Sphere", "Link Rope"])
        self.assertNotIn("1407", {r["owner"] for r in result["relics"]})
        session = await (await self.client.get("/api/hsr/session", headers=self.auth)).json()
        self.assertTrue({r["id"] for r in result["relics"]} <= {r["id"] for r in session["relics"]})
        self.assertGreater(result["total"], 0)
        self.assertEqual(result["unit"], "damage")
        if result["current_total"]:
            self.assertAlmostEqual(result["gain"], (result["total"] / result["current_total"] - 1) * 100)
        self.assertIn("CRIT Rate", [s["name"] for s in result["stats"]])
        self.assertEqual([(s["name"], s["pieces"]) for s in result["sets"]], [(SAMPLE_SETS[0], 4), (SAMPLE_SETS[1], 2)])
        self.assertEqual(result["light_cone"], {"id": "23014", "name": "I Shall Be My Own Sword", "level": 80, "rank": 1,
                                                "auto": False, "owner_name": None})
        self.assertEqual(result["team"], [{"id": "1306", "name": "Sparkle", "eidolon": 0}])
        self.assertNotIn("ignored", result)
        self.assertTrue(result["abilities"])

    async def test_settings_change_the_result(self):
        base = (await self.optimize(self.config()))["total"]
        changes = {
            "eidolon 6": lambda c: c["character"].update(eidolon=6),
            "superimposition 5": lambda c: c["character"]["light_cone"].update(rank=5),
            "another light cone": lambda c: c["character"].update(light_cone={"id": "23017", "rank": 1}),
            "no light cone": lambda c: c["character"].update(light_cone="none"),
            "level 60": lambda c: c["character"].update(level=60, ascension=4),
            "teammate eidolon": lambda c: c["teammates"][0].update(eidolon=6),
            "teammate light cone": lambda c: c["teammates"][0].update(light_cone={"id": "23021", "rank": 1}),
            "no teammate": lambda c: c.update(teammates=[]),
        }
        for name, change in changes.items():
            with self.subTest(name):
                self.session.calls.clear()
                config = self.config()
                change(config)
                self.assertNotAlmostEqual((await self.optimize(config))["total"], base, places=0)

    def test_request_from_settings(self):
        config = schema.check(self.config(enemies=5, exclude=["1407"]) | {"toggles": {"main.char.nothing": 1}},
                              self.ctx.meta.get()[0])
        config["teammates"][0].update(eidolon=2, light_cone={"id": "23021", "rank": 3}, relic_set="117", planar_set="305")
        req = web.engine.build_request(self.ctx, self.session, config)
        c = req.character
        self.assertEqual((c.id, c.level, c.ascension, c.eidolon, c.light_cone.id, c.light_cone.rank),
                         ("1212", 80, 6, 0, "23014", 1))
        self.assertEqual(c.abilities, {"skill": 10})
        self.assertEqual(sum(c.traces.values()), 1)  # only the one trace the page sent
        mate = req.teammates[0]
        self.assertEqual((mate.id, mate.eidolon, mate.light_cone.id, mate.light_cone.rank, mate.relic_set, mate.planar_set),
                         ("1306", 2, "23021", 3, "117", "305"))
        self.assertEqual((req.relic_sets, req.planar_sets), ([self.ids[SAMPLE_SETS[0]]], [self.ids[SAMPLE_SETS[1]]]))
        self.assertEqual((req.enemy.count, req.excluded_owners, req.speed, req.toggles), (5, ["1407"], True, {}))
        config["options"]["speed"] = False
        self.assertFalse(web.engine.build_request(self.ctx, self.session, config).speed)

    async def test_auto_light_cone(self):
        config = self.config()
        config["character"].pop("light_cone")  # default: the best owned one of the Path
        result = await self.optimize(config)
        cone = result["light_cone"]
        self.assertTrue(cone["auto"])
        self.assertTrue(cone["name"] and cone["owner_name"])
        self.assertGreaterEqual(result["light_cones_tried"], 1)

    async def test_toggles(self):
        resp = await self.post("toggles", {"character": {"id": "1407"}, "teammates": [{"id": "1306", "relic_set": "117"}],
                                           "options": {"relic_set": self.ids[SAMPLE_SETS[0]]}})
        self.assertEqual(resp.status, 200, await resp.text())
        data = await resp.json()
        groups = {g["key"]: g for g in data["groups"]}
        self.assertEqual(groups["main.char"]["group"], "character")
        self.assertEqual(groups["main.char"]["owner_name"], "Castorice")
        self.assertEqual(groups["tm0.char"]["group"], "teammates")
        self.assertIn("main.lc", groups)  # the auto light cone's
        self.assertEqual(groups["main.lc"]["group"], "light_cone")
        self.assertTrue(data["auto_light_cone"]["auto"])
        self.assertEqual([g["group"] for g in data["groups"]],
                         sorted((g["group"] for g in data["groups"]), key=["character", "light_cone", "sets", "teammates"].index))
        toggle = groups["main.char"]["toggles"][0]
        self.assertEqual(set(toggle), {"key", "id", "kind", "value", "default", "min", "max", "text", "options", "step"})
        # a toggle the page sends changes the result; unknown keys are dropped
        body = {"character": {"id": "1407"}, "teammates": [{"id": "1306"}]}
        before = await self.optimize(body)
        self.session.calls.clear()
        switch = next(t for t in groups["main.char"]["toggles"] if t["kind"] == "switch" and t["value"] == 1)
        after = await self.optimize(body | {"toggles": {switch["key"]: False, "tm2.char.nothing": 1}})
        self.assertEqual(after["toggles"], {switch["key"]: 0.0})
        self.assertNotAlmostEqual(after["total"], before["total"], places=0)

    async def test_approximate(self):
        from unittest import mock

        from bot.calc import registry

        ported = registry.characters()
        self.assertTrue(any(k.startswith("1006") for k in ported))
        # Silver Wolf without her definition, whichever characters are ported: the text fallback, flagged
        without = {k: v for k, v in ported.items() if not k.startswith("1006")}
        with mock.patch.object(registry, "characters", lambda: without):
            result = await self.optimize({"character": {"id": "1006"}})
        self.assertTrue(result["approximate"])
        self.assertTrue(result["approximate_reasons"])
        self.session.calls.clear()
        result = await self.optimize({"character": {"id": "1407"}})
        self.assertFalse(result["approximate"])

    async def test_progress_and_cancel(self):
        self.assertEqual(await (await self.client.get("/api/hsr/optimize/progress", headers=self.auth)).json(),
                         {"running": False})
        self.assertEqual(await (await self.post("optimize/cancel", b"")).json(), {"cancelled": False, "running": False})
        self.assertEqual((await self.client.get("/api/hsr/optimize/progress")).status, 401)
        job = web.engine.Run()
        job.cancel()
        with self.assertRaises(web.engine.Cancelled):
            job.reporter(0, 1, "Searching")(0.5)
        original = web.engine.Run
        web.engine.Run = lambda: job  # cancelled before it starts: the search stops at its first progress report
        try:
            resp = await self.post("optimize", self.config())
        finally:
            web.engine.Run = original
        self.assertEqual((resp.status, await resp.json()), (200, {"cancelled": True}))
        self.assertFalse(self.session.busy)
        # a finished run reports where it got to
        self.session.calls.clear()
        await self.optimize(self.config())
        done = await (await self.client.get("/api/hsr/optimize/progress", headers=self.auth)).json()
        self.assertEqual((done["running"], done["fraction"]), (False, 1.0))

    async def test_optimize_defaults_and_unowned(self):
        body = {"character": {"id": "1006"}}  # Silver Wolf isn't on the account
        result = await self.optimize(body)
        self.assertEqual((result["character"]["source"], result["current_total"]), ("unowned", None))
        resp = await self.post("optimize", {"character": {"id": "1006"}, "options": {"relic_set": self.ids["Musketeer of Wild Wheat"]}})
        self.assertEqual(resp.status, 422)
        self.assertIn("Musketeer of Wild Wheat", (await resp.json())["error"])
        resp = await self.post("optimize", {"character": {"id": "1006"}, "options": {"exclude": ["1006"]}})
        self.assertEqual(resp.status, 422)

    async def test_validation(self):
        bad = self.config()
        bad["character"].update(level=81, ascension=2, bogus=True, abilities={"1212002": 11, "9999": 1},
                                traces=["1006101"], light_cone={"id": "1", "rank": 6})
        bad["teammates"] = [{"id": "1212"}, {"id": "1306", "eidolon": 7}, {"id": "1407"}, {"id": "1409"}]
        bad["options"].update(relic_set=self.ids[SAMPLE_SETS[1]], speed="yes", enemies=2)
        bad["toggles"] = {"main.char.x": "on", "nope": 1}
        resp = await self.post("optimize", bad)
        self.assertEqual(resp.status, 400)
        data = await resp.json()
        fields = {d["field"] for d in data["details"]}
        self.assertEqual(data["error"], "invalid request")
        self.assertTrue({"character.bogus", "character.level", "character.abilities.1212002", "character.abilities.9999",
                         "character.traces[0]", "character.light_cone.id", "character.light_cone.rank", "teammates",
                         "options.relic_set", "options.speed", "options.enemies", "toggles.main.char.x",
                         "toggles.nope"} <= fields, fields)
        bad = self.config()
        bad["teammates"] = [{"id": "1212"}, {"id": "1306", "eidolon": 7}]
        bad["character"]["ascension"] = 3
        details = (await (await self.post("optimize", bad)).json())["details"]
        self.assertEqual({d["field"] for d in details}, {"teammates[0].id", "teammates[1].eidolon", "character.ascension"})
        for body, status in ((b"not json", 400), ([], 400), ({}, 400), ({"character": {"id": "99999"}}, 400),
                             (b"{" + b" " * (70 * 1024) + b"}", 413)):
            with self.subTest(body=str(body)[:30]):
                self.assertEqual((await self.post("optimize", body)).status, status)

    def test_ascension_rules(self):
        self.assertEqual([schema.ascension_for(n) for n in (1, 20, 21, 30, 31, 79, 80)], [0, 0, 1, 1, 2, 6, 6])
        self.assertTrue(schema.ascension_fits(20, 1))
        self.assertFalse(schema.ascension_fits(21, 0))
        self.assertFalse(schema.ascension_fits(50, 6))

    async def test_one_run_at_a_time_and_rate_limit(self):
        self.session.busy = True
        self.assertEqual((await self.post("optimize", self.config())).status, 409)
        self.session.busy = False
        self.session.calls.extend([time.time()] * 20)  # the limit counts real time
        resp = await self.post("optimize", self.config())
        self.assertEqual(resp.status, 429)
        self.assertIn("Retry-After", resp.headers)

    def kelz(self) -> dict:
        return json.loads((Path(__file__).parent / "fixtures" / "web_kelz_import.json").read_text(encoding="utf-8"))

    async def test_relic_import_and_merge(self):
        before = await (await self.client.get("/api/hsr/session", headers=self.auth)).json()
        self.assertIsNone(before["import"])
        self.assertEqual({r["source"] for r in before["relics"]}, {"enka"})
        resp = await self.post("relics/import", json.dumps(self.kelz()).encode())
        self.assertEqual(resp.status, 200, await resp.text())
        data = await resp.json()
        info = data["import"]
        # 7 pieces: one exact copy of Jingliu's Head, her Hands before upgrades (both already in the session), one
        # with an unknown set (skipped), and 4 new ones
        self.assertEqual((info["imported"], info["duplicates"], info["skipped"]), (4, 2, 1))
        self.assertIn("unknown set 999", info["skipped_reasons"][0])
        imported = [r for r in data["relics"] if r["source"] == "import"]
        self.assertEqual(len(imported), 4)
        self.assertEqual(len(data["relics"]), len(before["relics"]) + 4)
        self.assertTrue(all(r["id"].startswith("k") for r in imported))
        by_slot = {}
        for r in imported:
            by_slot.setdefault(r["slot"], []).append(r)
        # the Body the file put on Jingliu: the session shows another one there, so it is unequipped now
        self.assertEqual({r["owner"] for r in by_slot["Body"]}, {None})
        feet = by_slot["Feet"][0]  # worn by Silver Wolf, who isn't in the showcase
        self.assertEqual((feet["owner"], feet["owner_name"], feet["main"]), ("1006", "Silver Wolf", {"name": "SPD", "value": "25.0"}))
        session = await (await self.client.get("/api/hsr/session", headers=self.auth)).json()
        self.assertEqual(session["import"]["imported"], 4)
        # the search uses them: the god-roll CRIT DMG Body beats every worn one
        result = await self.optimize(self.config())
        body = next(r for r in result["relics"] if r["slot"] == "Body")
        self.assertEqual((body["source"], body["main"]["name"]), ("import", "CRIT DMG"))
        # importing again replaces the import; clearing it removes it
        again = await (await self.post("relics/import", json.dumps(self.kelz()).encode())).json()
        self.assertEqual(len(again["relics"]), len(data["relics"]))
        cleared = await self.client.delete("/api/hsr/relics/import", headers=self.auth)
        self.assertEqual(cleared.status, 200)
        cleared = await cleared.json()
        self.assertIsNone(cleared["import"])
        self.assertEqual([r["id"] for r in cleared["relics"]], [r["id"] for r in before["relics"]])
        self.session.calls.clear()
        result = await self.optimize(self.config())
        self.assertNotIn("import", {r["source"] for r in result["relics"]})

    async def test_relic_import_errors(self):
        cases = [
            (b"nope", "isn't JSON"),
            (b"[]", "isn't a relic file"),
            (json.dumps({"version": 3, "relics": []}).encode(), "version 3"),
            (json.dumps({"version": 4, "relics": [{"slot": "Head"}, 5]}).encode(), "No relic in the file could be read"),
            (json.dumps({"version": 4, "relics": [{}] * 6001}).encode(), "at most 6,000"),
        ]
        for body, message in cases:
            with self.subTest(message):
                resp = await self.post("relics/import", body)
                self.assertEqual(resp.status, 400)
                self.assertIn(message, (await resp.json())["error"])
        resp = await self.post("relics/import", io.BytesIO(b"x" * (5 * 1024 * 1024 + 1)))
        self.assertEqual(resp.status, 413)
        self.assertEqual((await self.client.post("/api/hsr/relics/import", data=b"{}")).status, 401)
        self.assertIsNone(self.session.import_info)
        self.session.busy = True
        self.assertEqual((await self.post("relics/import", json.dumps(self.kelz()).encode())).status, 409)
        self.session.busy = False

    def test_import_merge_rules(self):
        from bot.calc.relics import Relic
        from bot.web import imports

        def relic(uid, level=15, cr=0.0648, location="", set_id="104", slot="Head", subs=None):
            return Relic(uid=uid, set_id=set_id, slot=slot, rarity=5, level=level, main="hp", main_value=705.6,
                         subs=subs or {"cr": cr, "spd": 2.3}, location=location)

        live = [relic("r1", location="1212")]
        same = relic("relic_1", cr=0.06481, location="")  # the same piece, values within display rounding, unequipped
        upgraded = relic("relic_2", level=12, cr=0.0324, location="1212")
        other = relic("relic_3", location="1212", subs={"cd": 0.1})
        twins = [relic("relic_4", location="", subs={"be": 0.1}), relic("relic_4", location="", subs={"be": 0.1})]
        kept, dupes = imports.merge([same, upgraded, other, *twins], [{"_uid": "x"}] * 5, live)
        self.assertEqual(dupes, 2)
        self.assertEqual([r.location for r, _ in kept], ["", "", ""])  # the other Head moved off Jingliu
        self.assertEqual(len({r.uid for r, _ in kept}), 3)
        self.assertEqual(imports.shown("spd", 2.2999999), "2.3")
        self.assertEqual(imports.shown("cr", 0.06480), "6.4%")
        self.assertEqual(imports.shown("hp", 705.6), "705")

if __name__ == "__main__":
    unittest.main()
