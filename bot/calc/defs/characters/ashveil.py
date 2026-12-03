# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1500/Ashveil.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.
"""Ashveil."""

import math

from ...model import (Ability, AshHit, Call, CharacterDef, Effect, Eidolon, Hit, IfV, Not, On, P, T, Tag, Toggle,
                      Trace)

ENH_FUA = On("enhancedFua")
BAIT = On("baitActive")


def _stacks(ctx) -> float:
    """Gluttony stacks: 12 at most (E2: 18)."""
    return min(ctx.toggle("gluttonyStacks"), 18 if ctx.eidolon >= 2 else 12)


def _bites(ctx) -> float:
    """Extra hits of the enhanced Follow-up ATK: one per 4 Gluttony stacks."""
    return math.floor(_stacks(ctx) / 4)


def _avg_stacks(ctx) -> float:
    """Fribbels: the enhanced Follow-up ATK's DMG bonus uses the average stack count while the bites consume them."""
    s = _stacks(ctx)
    if not ctx.toggle("enhancedFua"):
        return s
    held = [s - 4 * i for i in range(int(s // 4) + 1)]
    return sum(held) / len(held)


DEFINITION = CharacterDef(
    id="1504",
    name="Ashveil",
    source="src/lib/conditionals/character/1500/Ashveil.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0) + IfV(On("targetBait"), P("skill", 2)),
                                       toughness=20)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=30)]),
        # Talent Follow-up ATK; enhanced (after the Ultimate): + one bite per 4 Gluttony stacks
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("talent", 3) + IfV(ENH_FUA, P("ult", 3) * Call(_bites, "bites")),
                                   toughness=5)],
                       # 10 hits, and 10 more per bite when enhanced (Fribbels' eFuaHitCountMultiByBite)
                       ashblazing=lambda ctx: [AshHit("single", 0.10)] * (10 * (1 + (_bites(ctx) if ctx.toggle("enhancedFua") else 0)))),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        # A4: Follow-up DMG +80%, and +10% per Gluttony stack
        Effect("dmg", T(2, 0), tags=Tag.FUA, when=Trace(2), source="Trace A4"),
        Effect("dmg", T(2, 2) / T(2, 1) * Call(_avg_stacks, "Gluttony stacks"), tags=Tag.FUA, when=Trace(2),
               source="Trace A4 (Gluttony)"),
        Effect("atk%", 0.40, when=Eidolon(4) & On("e4AtkBuff"), source="E4"),
        Effect("dmg", 0.04 * Call(lambda ctx: min(30, ctx.toggle("e6GluttonyGainedStacks")), "Gluttony gained"),
               when=Eidolon(6), source="E6"),
        # A6: allies' CRIT DMG +40%, Follow-up CRIT DMG +80% more
        Effect("cd", T(3, 0), target="team", when=Trace(3), source="Trace A6"),
        Effect("cd", T(3, 1), target="team", tags=Tag.FUA, when=Trace(3), source="Trace A6 (Follow-up)"),
        Effect("def_pen", P("skill", 3), target="team", when=BAIT, source="Skill (Bait)"),
        Effect("vuln", IfV(On("e1TargetHpBelow50"), 0.36, 0.24), target="team",
               when=Eidolon(1) & (On("e1TargetHpBelow50") | On("e1DmgVulnerability")), source="E1"),
        Effect("res_pen", 0.20, target="team", when=Eidolon(6) & BAIT, source="E6"),
    ],
    toggles=[
        Toggle("baitActive", default=1, text="Bait on the field"),
        Toggle("targetBait", default=1, text="Skill target is already the Bait"),
        Toggle("enhancedFua", default=0, text="Enhanced Follow-up ATK"),
        Toggle("gluttonyStacks", "slider", default=18, max=18, text="Gluttony stacks (12, E2: 18)"),
        Toggle("e1DmgVulnerability", default=1, text="E1: DMG taken"),
        Toggle("e1TargetHpBelow50", default=1, text="E1: enemy at 50% HP or lower"),
        Toggle("e4AtkBuff", default=1, text="E4: ATK after the Ultimate"),
        Toggle("e6GluttonyGainedStacks", "slider", default=30, max=30, text="E6: Gluttony stacks gained"),
    ],
    rotation=["ult", "fua", "skill", "fua", "fua", "fua"],
)
