# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1500/SilverWolfLv999.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Silver Wolf LV.999. 150608 is the enhanced Basic ATK, 150621 her Elation Skill; "lootbox" is the Top Loot Box
(Fribbels' UNIQUE ability)."""

import math

from ...model import (Ability, Call, CharacterDef, Effect, Eidolon, Enemies, Hit, IfV, Min, Not, On, P, Scale,
                      StatAtLeast, T, Tag, TeamHas, Tog, Toggle, Trace)

ENH_BASIC = "{id}08"
ELATION_SKILL = "{id}21"
AHA = "1511"
GODMODE = On("godmodePlayer")
BANGER = On("certifiedBanger")
CB = Tog("certifiedBangerStacks")
# Hidden MMR, at most 300 (Faces of Elation: 360, Aha E2: 999)
MMR = Min(Tog("hiddenMmr"), IfV(TeamHas(AHA, 2), 999, IfV(TeamHas(AHA), 360, 300)))
CR_PER = P("talent", 3)
CD_PER = P("talent", 5)


def _mmr_mult(ctx) -> float:
    """Enhanced Basic ATK: +15% per 60 Hidden MMR, two steps at most."""
    return 1 + 0.15 * min(math.floor(MMR.resolve(ctx) / 60), 2)


def talent_hit():
    return Hit("elation", Tag.ELATION, elation_scaling=P("talent", 2), punchline=CB, when=BANGER,
               label="Talent Elation DMG")


DEFINITION = CharacterDef(
    id="1506",
    name="Silver Wolf LV.999",
    source="src/lib/conditionals/character/1500/SilverWolfLv999.ts",
    abilities={
        "basic": Ability("basic", [
            Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10, when=Not(GODMODE)),
            Hit("elation", Tag.ELATION, punchline=CB, toughness=10 / Enemies() + 10, when=GODMODE,
                elation_scaling=(P("basic", 0, sid=ENH_BASIC) + P("basic", 3, sid=ENH_BASIC)) / Enemies()
                * Call(_mmr_mult, "Hidden MMR multiplier"), label="Bonus Stage: αWolf Instant"),
            talent_hit(),
        ]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=10), talent_hit()]),
        "ult": Ability("ult", [], turn=False),
        "elation_skill": Ability("elation_skill", [
            Hit("elation", Tag.ELATION, when=GODMODE,
                elation_scaling=P("elation_skill", 0, sid=ELATION_SKILL) * P("elation_skill", 1, sid=ELATION_SKILL)
                / Enemies(),
                punchline=Tog("punchlineStacks") * IfV(Eidolon(4) & On("e4PunchlineBoost"), 6, 1),
                toughness=P("elation_skill", 1, sid=ELATION_SKILL) * 10 / Enemies()),
        ], turn=True),
        "lootbox": Ability("lootbox", [Hit("elation", Tag.ELATION, elation_scaling=P("ult", 2) / Enemies(),
                                           punchline=CB, toughness=10, label="Top Loot Box")], turn=True),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        # Talent: Hidden MMR raises CRIT Rate up to 100%, the rest goes to CRIT DMG at twice the rate. The Scales read
        # the CRIT Rate with the first effect included: what is above 100% is taken back and turned into CRIT DMG.
        Effect("cr", MMR * CR_PER, as_teammate="main_only", source="Talent (Hidden MMR)"),
        Effect("cr", Scale("cr", -1, above=1, cap=0), as_teammate="main_only",
               source="Talent (Hidden MMR over 100% CRIT Rate)"),
        Effect("cd", Scale("cr", CD_PER / CR_PER, above=1, cap=MMR * CD_PER), as_teammate="main_only",
               source="Talent (Hidden MMR to CRIT DMG)"),
        # A2: Elation +50% at 160 SPD, +2% per SPD above (100 at most)
        Effect("elation", T(1, 1), when=Trace(1) & On("spdToElation") & StatAtLeast("spd", 160),
               as_teammate="main_only", source="Trace A2 (160 SPD)"),
        Effect("elation", Scale("spd", T(1, 3), above=T(1, 0), step=T(1, 2), cap=T(1, 3) * T(1, 4)),
               when=Trace(1) & On("spdToElation"), as_teammate="main_only", source="Trace A2 (SPD over 160)"),
        Effect("merrymaking", 0.50, actions=("basic",), when=Eidolon(6) & On("e6Merrymake"), as_teammate="main_only",
               source="E6"),
        Effect("cd", IfV(TeamHas(AHA), 0.40), as_teammate="main_only", source="Faces of Elation"),
        Effect("vuln", 0.20, target="team", when=Eidolon(1) & On("e1Vulnerability"), source="E1"),
        # E6: All-Type Base RES to 0 (Fribbels: the enemy's DMG RES, 20% by default)
        Effect("res_pen", 0.20, target="team", when=Eidolon(6) & On("e6ResPen"), source="E6"),
    ],
    toggles=[
        Toggle("godmodePlayer", default=1, text="Godmode Player"),
        Toggle("certifiedBanger", default=1, text="Certified Banger"),
        Toggle("punchlineStacks", "slider", default=30, max=200, text="Punchline"),
        Toggle("certifiedBangerStacks", "slider", default=60, max=200, text="Certified Banger Punchline"),
        Toggle("hiddenMmr", "slider", default=120, max=999, text="Hidden MMR"),
        Toggle("spdToElation", default=1, text="A2: SPD to Elation"),
        Toggle("e1Vulnerability", default=1, text="E1: DMG taken"),
        Toggle("e4PunchlineBoost", default=1, text="E4: Elation Skill Punchline x6"),
        Toggle("e6Merrymake", default=1, text="E6: Enhanced Basic Merrymaking"),
        Toggle("e6ResPen", default=1, text="E6: RES reduction"),
    ],
    rotation=["ult", "basic", "lootbox", "lootbox", "elation_skill", "basic", "lootbox", "lootbox", "basic",
              "lootbox", "lootbox", "elation_skill"],
    notes=["Hidden MMR's CRIT Rate / CRIT DMG split is linear (Fribbels rounds the CRIT Rate points up).",
           "Faces of Elation counts whenever Aeon Aha is in the team."],
)
