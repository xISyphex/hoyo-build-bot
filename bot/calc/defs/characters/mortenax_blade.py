# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1500/MortenaxBlade.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Mortenax Blade. 150708 is the enhanced Basic ATK and 150714 the enhanced Ultimate (Infinite Fury)."""

from ...model import (Ability, CharacterDef, Effect, Eidolon, Enemies, Hit, IfV, Not, On, P, T, Tag, TeamPath, Toggle,
                      Trace)

FURY = On("infiniteFuryActive")
ZONE = On("ultZone")
ENH_BASIC = "{id}08"
ENH_ULT = "{id}14"
OTHER_NIHILITY = TeamPath("Nihility", 2)
# Skill (and the Talent's extra Skill, a Follow-up ATK): AoE #1 + #2 bounces of #3 spread over the enemies
SKILL_HP = P("skill", 0) + P("skill", 2) * P("skill", 1) / Enemies()
SKILL_TOUGHNESS = 10 + 5 * P("skill", 1) / Enemies()

DEFINITION = CharacterDef(
    id="1507",
    name="Mortenax Blade",
    source="src/lib/conditionals/character/1500/MortenaxBlade.ts",
    abilities={
        "basic": Ability("basic", [
            Hit("crit", Tag.BASIC, hp=P("basic", 0), toughness=10, when=Not(FURY)),
            Hit("crit", Tag.BASIC, hp=P("basic", 0, sid=ENH_BASIC), toughness=10, when=FURY),
        ]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, hp=SKILL_HP, toughness=SKILL_TOUGHNESS)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, hp=P("ult", 0, sid=ENH_ULT) * IfV(Eidolon(6) & On("e6EnhancedUlt"), 1.5, 1),
                                   toughness=20, when=FURY)]),
        "fua": Ability("fua", [Hit("crit", Tag.SKILL | Tag.FUA, hp=SKILL_HP, toughness=SKILL_TOUGHNESS)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cr", P("ult", 1), when=FURY, as_teammate="main_only", source="Ultimate (Infinite Fury)"),
        Effect("cd", P("ult", 2), when=FURY, as_teammate="main_only", source="Ultimate (Infinite Fury)"),
        Effect("dmg_red", T(2, 1), when=Trace(2) & ZONE, as_teammate="main_only", source="Trace A4"),
        Effect("dmg", T(3, 2), when=Trace(3) & ZONE & ~OTHER_NIHILITY, as_teammate="main_only",
               source="Trace A6 (no other Nihility)"),
        Effect("def_pen", P("ult", 6), target="team", when=ZONE, source="Balefire Bind"),
        Effect("vuln", P("ult", 3), target="team", when=ZONE, source="Balefire Bind"),
        Effect("dmg", T(3, 0), target="team", when=Trace(3) & ZONE, source="Trace A6"),
        Effect("dmg", 0.50, target="team", when=Eidolon(4) & ZONE & On("e4DmgBoost"), source="E4"),
        Effect("dmg", T(3, 1), target="team", tags=Tag.ULT, when=Trace(3) & ZONE & OTHER_NIHILITY,
               source="Trace A6 (other Nihility)"),
        Effect("res_pen", 0.20, target="team", when=Eidolon(1) & ZONE & On("e1ResPen"), source="E1"),
        # E2: allies' Ultimates count as Follow-up ATKs, so the Follow-up DMG bonus reaches them too
        Effect("dmg", 0.75, target="team", tags=Tag.FUA | Tag.ULT, when=Eidolon(2) & On("e2FuaDmgBoost"), source="E2"),
    ],
    toggles=[
        Toggle("infiniteFuryActive", default=1, text="Infinite Fury"),
        Toggle("ultZone", default=1, text="Ultimate Zone"),
        Toggle("e1ResPen", default=1, text="E1: RES reduction"),
        Toggle("e2FuaDmgBoost", default=1, text="E2: Follow-up DMG (Ultimates included)"),
        Toggle("e4DmgBoost", default=1, text="E4: DMG"),
        Toggle("e6EnhancedUlt", default=1, text="E6: enhanced Ultimate multiplier"),
    ],
    rotation=["ult", "skill", "fua", "fua"],
    notes=["E2's Follow-up typing of allies' Ultimates only adds the E2 Follow-up DMG bonus to them, not other "
           "Follow-up buffs."],
)
