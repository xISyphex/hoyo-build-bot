# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1300/Boothill.ts, branch main as of 2026-11-28. Numbers re-pointed to game data params.
"""Boothill. In Standoff his Basic ATK is Fanning the Hammer (131508), and on a Weakness Broken target it adds the
Talent's Break DMG (70% / 120% / 170% by Pocket Trickshot stacks, E6 + 40%). A2 turns Break Effect into CRIT."""

from ...model import (Ability, AshHit, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, Scale, T, Tag, Tog, TogAtLeast,
                      Toggle, Trace)

STANDOFF = On("standoffActive")
STACKS = Tog("pocketTrickshotStacks")
TALENT_BREAK = IfV(TogAtLeast("pocketTrickshotStacks", 3), P("talent", 2),
                   IfV(TogAtLeast("pocketTrickshotStacks", 2), P("talent", 1),
                       IfV(TogAtLeast("pocketTrickshotStacks", 1), P("talent", 0))))

DEFINITION = CharacterDef(
    id="1315",
    name="Boothill",
    source="src/lib/conditionals/character/1300/Boothill.ts",
    abilities={
        "basic": Ability("basic", [
            Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10, when=~STANDOFF),
            Hit("crit", Tag.BASIC, atk=P("basic", 0, sid="{id}08"), toughness=20 * (1 + P("talent", 3) * STACKS),
                when=STANDOFF, label="Fanning the Hammer"),
            Hit("break", Tag.BREAK, special=TALENT_BREAK + IfV(Eidolon(6) & On("e6AdditionalBreakDmg"), 0.40),
                when=STANDOFF & On("talentBreakDmgScaling"), label="Talent Break DMG"),
        ]),
        "skill": Ability("skill", [], turn=False),  # enters the Standoff; the turn does not end
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=30)],
                       ashblazing=[AshHit("single", 0.20), AshHit("single", 0.80)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        # A2 "Ghost Load": CRIT Rate + 10% / CRIT DMG + 50% of Break Effect, at most 30% / 150%
        Effect("cr", Scale("be", T(1, 0), cap=T(1, 1), convertible=False), when=Trace(1) & On("beToCritBoost"),
               as_teammate="main_only", unconvertible=True, source="Trace A2"),
        Effect("cd", Scale("be", T(1, 2), cap=T(1, 3), convertible=False), when=Trace(1) & On("beToCritBoost"),
               as_teammate="main_only", unconvertible=True, source="Trace A2"),
        Effect("be", 0.30, when=Eidolon(2) & On("e2BeBuff"), as_teammate="main_only", source="E2"),
        Effect("vuln", P("skill", 0), when=STANDOFF, as_teammate="main_only", source="Skill"),
        Effect("def_pen", 0.16, when=Eidolon(1) & On("e1DefShred"), as_teammate="main_only", source="E1"),
        Effect("vuln", 0.12, when=Eidolon(4) & STANDOFF & On("e4TargetStandoffVulnerability"),
               as_teammate="main_only", source="E4"),
    ],
    toggles=[
        Toggle("standoffActive", default=1, text="Standoff (enhanced Basic ATK)"),
        Toggle("pocketTrickshotStacks", "slider", default=3, max=3, text="Pocket Trickshot stacks"),
        Toggle("beToCritBoost", default=1, text="A2: Break Effect to CRIT"),
        Toggle("talentBreakDmgScaling", default=1, text="Talent Break DMG (target Weakness Broken)"),
        Toggle("e1DefShred", default=1, text="E1: DEF ignore"),
        Toggle("e2BeBuff", default=1, text="E2: Break Effect"),
        Toggle("e4TargetStandoffVulnerability", default=1, text="E4: Standoff vulnerability"),
        Toggle("e6AdditionalBreakDmg", default=1, text="E6: extra Talent Break DMG"),
    ],
    rotation=["skill", "ult", "basic", "break", "basic", "basic", "break"],
    broken_when=On("talentBreakDmgScaling"),
    notes=["The Talent's Toughness cap (16x a Basic ATK's Toughness reduction: 160) is not applied; it only matters "
           "against enemies with more than 160 Toughness."],
)
