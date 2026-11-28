# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/8000/TrailblazerPreservation.ts, branch main as of 2026-11-28. Numbers re-pointed to game data params.
"""Trailblazer (Preservation), 8003 and 8004. Fribbels scores them by the Talent's Shield (DEF x scaling + flat; E2
adds 2% of DEF + 27 per the game text, which Fribbels leaves out). Skill 800308 is the enhanced Basic ATK."""

from dataclasses import replace

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, T, Tag, Tog, Toggle, Trace

ENH = On("enhancedBasic")

_BASE = CharacterDef(
    id="8003",
    name="Trailblazer (Preservation)",
    source="src/lib/conditionals/character/8000/TrailblazerPreservation.ts",
    abilities={
        # E1: + 25% of DEF (enhanced: 50%)
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=IfV(ENH, P("basic", 0, sid="{id}08"), P("basic", 0)),
                                       def_=IfV(Eidolon(1), IfV(ENH, 0.50, 0.25)), toughness=IfV(ENH, 20, 10))]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), def_=P("ult", 1), toughness=20)]),
        "shield": Ability("shield", [Hit("buff", Tag.NONE, src="def", ratio=P("talent", 0) + IfV(Eidolon(2), 0.02),
                                         flat=P("talent", 3) + IfV(Eidolon(2), 27), label="Talent Shield")],
                          turn=False),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("def%", 0.10 * Tog("e6DefStacks"), when=Eidolon(6), as_teammate="main_only", source="E6"),
        Effect("atk%", T(3, 1), when=Trace(3) & On("shieldActive"), as_teammate="main_only", source="Trace A6"),
    ],
    toggles=[
        Toggle("enhancedBasic", default=1, text="Enhanced Basic ATK"),
        Toggle("skillActive", default=1, text="Skill DMG reduction (not scored)"),
        Toggle("shieldActive", default=1, text="A6: ATK while Shielded"),
        Toggle("e6DefStacks", "slider", default=3, max=3, text="E6: DEF stacks"),
    ],
    rotation=["shield"],
    notes=["As the main character they are scored by the Talent's Shield (Fribbels' combo is two of them)."],
)

DEFINITIONS = [_BASE, replace(_BASE, id="8004")]
