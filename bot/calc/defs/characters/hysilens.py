# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1400/Hysilens.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.
"""Hysilens."""

import math

from ...model import (Ability, Call, CharacterDef, Effect, Eidolon, Hit, IfV, Min, On, P, Scale, T, Tag, Tog, Toggle,
                      Trace)

ZONE = On("ultZone")
DETONATE = IfV(On("dotDetonation"), 1.5, 1)  # A4: the Ultimate detonates the DoTs at 150%
# Talent DoT (Wind Shear / Burn / Shock, and Bleed up to the same ATK multiplier); E1 inflicts it twice
TALENT_DOT = P("talent", 1) * IfV(Eidolon(1) & On("e1Buffs"), 2, 1) * DETONATE
# Zone's Physical DoT: up to 8 instances (E6: 12, +20% multiplier)
ULT_STACKS = Min(Tog("ultDotStacks"), IfV(Eidolon(6), 12, 8))
ULT_DOT = ULT_STACKS * (P("ult", 3) + IfV(Eidolon(6) & On("e6Buffs"), 0.20))


def dot(element, atk):
    return Hit("dot", Tag.DOT, element=element, atk=atk, dot_chance=1.0, tick=Tog("tickCoefficient"),
               label=f"{element} DoT")


def e2_dmg(ctx) -> float:
    """A6's DMG bonus from the teammate Hysilens' own EHR (E2 gives it to all allies)."""
    return max(0.0, min(0.90, 0.15 * math.floor(round((ctx.toggle("e2TeammateEhr") - 0.60) / 0.10, 6))))


DEFINITION = CharacterDef(
    id="1410",
    name="Hysilens",
    source="src/lib/conditionals/character/1400/Hysilens.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=10)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20)]),
        "dot": Ability("dot", [dot("Fire", TALENT_DOT), dot("Wind", TALENT_DOT), dot("Lightning", TALENT_DOT),
                               dot("Physical", TALENT_DOT), dot("Physical", ULT_DOT)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        # A6: DMG +15% per 10% EHR above 60%, at most 90%
        Effect("dmg", Scale("ehr", T(3, 2), above=T(3, 0), step=T(3, 1), cap=T(3, 3), convertible=False),
               when=Trace(3) & On("ehrToDmg"), as_teammate="main_only", source="Trace A6"),
        Effect("dmg", Call(e2_dmg, "A6 DMG from Hysilens' EHR"), target="team", when=Eidolon(2),
               as_teammate="teammate_only", source="E2"),
        Effect("final", 0.16, target="team", tags=Tag.DOT, when=Eidolon(1) & On("e1Buffs"), source="E1"),
        Effect("vuln", P("skill", 2), target="team", when=On("skillVulnerability"), source="Skill"),
        Effect("def_pen", P("ult", 2), target="team", when=ZONE, source="Ultimate"),
        Effect("res_pen", 0.20, target="team", when=Eidolon(4) & ZONE & On("e4ResPen"), source="E4"),
    ],
    toggles=[
        Toggle("tickCoefficient", "slider", default=1.25, max=5, text="DoT ticks counted per DoT entry"),
        Toggle("skillVulnerability", default=1, text="Skill DMG taken"),
        Toggle("ultZone", default=1, text="Ultimate Zone"),
        Toggle("ultDotStacks", "slider", default=12, max=12, text="Zone DoT instances (8, E6: 12)"),
        Toggle("ehrToDmg", default=1, text="A6: EHR to DMG"),
        Toggle("dotDetonation", default=0, text="A4: Ultimate DoT detonation"),
        Toggle("e1Buffs", default=1, text="E1: DoT multiplier and second Talent DoT"),
        Toggle("e2TeammateEhr", "slider", default=1.2, max=1.2, text="E2: Hysilens' EHR (as a teammate)"),
        Toggle("e4ResPen", default=1, text="E4: RES PEN"),
        Toggle("e6Buffs", default=1, text="E6: Zone DoT multiplier"),
    ],
    rotation=["ult", "dot", "skill", "dot", "skill", "dot", "basic", "dot"],
    notes=["Cyrene's special effect is not modelled."],
)
