# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/8000/TrailblazerRemembrance.ts, branch main as of 2026-11-28. Numbers re-pointed to game data params.
"""Trailblazer (Remembrance), 8007 and 8008, and the memosprite Mem. Fribbels scores them by Mem's team CRIT DMG
buff (1800703: 12% of Mem's CRIT DMG + 24% at Lv. 6), so as the main character that buff is the score. As a
teammate they give that CRIT DMG from Mem's CRIT DMG (memCDValue) and Mem's Support True DMG (1800707, + A6 from
the main character's Max Energy, + E4) with (E1) CRIT Rate. Mem's skills are listed under 8007 in the game data, so both
genders read them by that id."""

from dataclasses import replace

from ...model import (Ability, Call, CharacterDef, Effect, Eidolon, Hit, IfV, Memo, On, P, Scale, Tag, Tog, Toggle,
                      Trace)

CD_RATIO = P("memo_talent", 0, sid="1800703")
CD_FLAT = P("memo_talent", 1, sid="1800703")
SUPPORT = On("memsSupport")


def _a6_energy(ctx) -> float:
    """A6: +2% True DMG per 10 Max Energy of the main character above 100, at most 20%."""
    if not ctx.has_trace(3):
        return 0.0
    over, step, per, cap = (ctx.trace_param(3, i) for i in range(4))
    sp = ctx.gd.character(ctx.team.main_id).get("max_sp", 0)
    return min(cap, max(0.0, (sp - over) // step) * per) if step else 0.0


TRUE_DMG = (P("memo_skill", 0, sid="1800707") + IfV(On("energyTrueDmgValue"), Call(_a6_energy, "A6 Max Energy bonus"))
            + IfV(Eidolon(4) & On("e4TrueDmgBoost"), 0.06))

_BASE = CharacterDef(
    id="8007",
    name="Trailblazer (Remembrance)",
    source="src/lib/conditionals/character/8000/TrailblazerRemembrance.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT | Tag.MEMO, atk=P("ult", 0), toughness=20, entity="memo")]),
        "memo_skill": Ability("memo_skill", [Hit("crit", Tag.MEMO, entity="memo", toughness=15,
                                                 atk=Tog("memoSkillHits") * P("memo_skill", 0, sid="1800701")
                                                 + P("memo_skill", 2, sid="1800701"))]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="cd", ratio=CD_RATIO, flat=CD_FLAT, entity="memo",
                                     label="Mem's team CRIT DMG buff")], turn=False),
    },
    effects=[
        # Mem's CRIT DMG buff on the Trailblazer and Mem themselves
        Effect("cd", Scale("cd", CD_RATIO), target="self+memo", when=On("teamCdBuff"), as_teammate="main_only",
               unconvertible=True, source="Mem talent"),
        Effect("cd", CD_FLAT, target="self+memo", when=On("teamCdBuff"), as_teammate="main_only", unconvertible=True,
               source="Mem talent"),
        Effect("cr", 1.00, target="memo", tags=Tag.ULT, when=Eidolon(6) & On("e6UltCrBoost"), as_teammate="main_only",
               source="E6"),
        # as a teammate
        Effect("cd", CD_RATIO * Tog("memCDValue") + CD_FLAT, target="team", when=On("teamCdBuff"),
               as_teammate="teammate_only", unconvertible=True, source="Mem talent"),
        Effect("true", TRUE_DMG, target="ally", when=SUPPORT & ~Eidolon(1), as_teammate="teammate_only",
               source="Mem's Support"),
        Effect("true", TRUE_DMG, target="ally+memo", when=SUPPORT & Eidolon(1), as_teammate="teammate_only",
               source="Mem's Support"),
        Effect("cr", 0.10, target="ally+memo", when=SUPPORT & Eidolon(1) & On("e1CrBuff"), as_teammate="teammate_only",
               source="E1"),
    ],
    toggles=[
        Toggle("memoSkillHits", "slider", default=4, max=4, text="Mem's Skill hits on the target"),
        Toggle("teamCdBuff", default=1, text="Mem's team CRIT DMG buff"),
        Toggle("memsSupport", default=0, teammate_default=1, text="Mem's Support on the main character"),
        Toggle("energyTrueDmgValue", default=0, teammate_default=1, text="A6: True DMG from Max Energy"),
        Toggle("e1CrBuff", default=0, teammate_default=1, text="E1: CRIT Rate with Mem's Support"),
        Toggle("e4TrueDmgBoost", default=0, text="E4: True DMG for 0 Max Energy allies"),
        Toggle("e6UltCrBoost", default=1, text="E6: Ultimate CRIT Rate 100%"),
        Toggle("memCDValue", "slider", default=2.5, max=4.0, text="Mem's CRIT DMG (as a teammate)"),
    ],
    rotation=["buff"],
    memo=Memo("Mem", atk_scale=1.0, def_scale=1.0, hp_scale=0.80, hp_flat=640, spd_flat=130),
    notes=["As the main character they are scored by Mem's team CRIT DMG buff (Fribbels' support score).",
           "Mem's Max HP uses the Talent's Lv. 10 numbers (80% + 640) whatever the level; it does not change damage."],
)

DEFINITIONS = [_BASE, replace(_BASE, id="8008")]
