# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1000/Archer.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Archer. With Rin Tohsaka (1508) in the team the combo ends with their joint Follow-up ATK (300% of ATK, 330% when
Rin is E5 or higher: Fribbels' uniqueAbility(5))."""

from ...model import (Ability, AshHit, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, T, Tag, TeamHas, Tog, Toggle,
                      Trace)

RIN = "1508"

DEFINITION = CharacterDef(
    id="1015",
    name="Archer",
    source="src/lib/conditionals/character/1000/Archer.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=30)]),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("talent", 0), toughness=10)],
                       ashblazing=[AshHit("single", 1.0)]),
        # Joint Follow-up ATK with Rin Tohsaka; Ashblazing order: 4 AoE hits of 25%
        "joint": Ability("joint", [Hit("crit", Tag.FUA, atk=IfV(TeamHas(RIN, 5), 3.30, 3.00), when=TeamHas(RIN),
                                       label="Joint Follow-up ATK (Rin Tohsaka)")],
                         ashblazing=[AshHit("aoe", 0.25)] * 4),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        # A6 "Guardian": CRIT DMG +120%
        Effect("cd", T(3, 0), when=Trace(3) & On("cdBuff"), as_teammate="main_only", source="Trace A6"),
        # Circuit Connection: Skill DMG +100% per stack (2 stacks, E6: 3)
        Effect("dmg", P("skill", 1) * Tog("skillEnhances"), tags=Tag.SKILL, as_teammate="main_only", source="Skill"),
        Effect("dmg", 1.50, tags=Tag.ULT, when=Eidolon(4) & On("e4UltDmg"), as_teammate="main_only", source="E4"),
        Effect("def_pen", 0.20, tags=Tag.SKILL, when=Eidolon(6) & On("e6Buffs"), as_teammate="main_only", source="E6"),
        Effect("res_pen", 0.20, target="team", element="Quantum", when=Eidolon(2) & On("e2QuantumResPen"),
               source="E2"),
    ],
    toggles=[
        Toggle("cdBuff", default=1, text="A6: CRIT DMG"),
        Toggle("skillEnhances", "slider", default=2, max=3, text="Skill DMG stacks (E6: up to 3)"),
        Toggle("e2QuantumResPen", default=1, text="E2: Quantum RES reduction"),
        Toggle("e4UltDmg", default=1, text="E4: Ultimate DMG"),
        Toggle("e6Buffs", default=1, text="E6: Skill DEF ignore"),
    ],
    rotation=["ult", "skill", "skill", "skill", "skill", "skill", "joint", "fua", "fua"],
    notes=["Skill DMG stacks are one slider for every Skill of the combo (Fribbels' simple mode); its default is 2 "
           "whatever the eidolon (Fribbels: 3 at E6)."],
)
