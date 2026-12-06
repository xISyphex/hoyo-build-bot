# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/8000/TrailblazerDestruction.ts, branch main as of 2026-11-28. Numbers re-pointed to game data params.
"""Trailblazer (Destruction), 8001 and 8002. The enhancedUlt switch picks Blowout: RIP Home Run (A6 DMG)."""

from dataclasses import replace

from ...model import Ability, AshHit, Broken, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, T, Tag, Tog, Toggle, Trace

ENH = On("enhancedUlt")
STACKS = Tog("talentStacks")

_BASE = CharacterDef(
    id="8001",
    name="Trailblazer (Destruction)",
    source="src/lib/conditionals/character/8000/TrailblazerDestruction.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=IfV(ENH, P("ult", 1), P("ult", 0)), toughness=IfV(ENH, 20, 30))],
                       ashblazing=[AshHit("single", 1.0)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("atk%", P("talent", 0) * STACKS, as_teammate="main_only", source="Talent"),
        Effect("def%", T(2, 0) * STACKS, when=Trace(2), as_teammate="main_only", source="Trace A4"),
        Effect("cr", 0.25, when=Eidolon(4) & Broken(), as_teammate="main_only", source="E4"),
        Effect("dmg", T(3, 0), tags=Tag.SKILL, when=Trace(3), as_teammate="main_only", source="Trace A6"),
        Effect("dmg", T(3, 0), tags=Tag.ULT, when=Trace(3) & ENH, as_teammate="main_only", source="Trace A6"),
    ],
    toggles=[
        Toggle("enhancedUlt", default=1, text="Ultimate: Blowout: RIP Home Run"),
        Toggle("talentStacks", "slider", default=2, max=2, text="Talent ATK stacks"),
    ],
    rotation=["ult", "skill", "skill", "skill"],
)

DEFINITIONS = [_BASE, replace(_BASE, id="8002")]
