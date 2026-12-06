# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/Guinaifen.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Guinaifen. Fribbels has no damage combo for her and sorts her builds by SPD, so as the main character she is scored
by her SPD; as a teammate she gives Firekiss vulnerability and (E1) Effect RES reduction."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, Min, On, P, T, Tag, Tog, Toggle, Trace

STACKS = Min(Tog("talentDebuffStacks"), IfV(Eidolon(6), 4, 3))

DEFINITION = CharacterDef(
    id="1210",
    name="Guinaifen",
    source="src/lib/conditionals/character/1200/Guinaifen.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20)]),
        # Burn: 100% chance from the Skill, 80% from the Basic ATK (A2); E2 +40%
        "dot": Ability("dot", [Hit("dot", Tag.DOT, atk=P("skill", 3) + IfV(Eidolon(2) & On("e2BurnMultiBoost"), 0.40),
                                   dot_chance=IfV(On("skillDot"), 1.0, T(1, 0)), label="Burn")]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="spd", ratio=1.0, label="SPD")], turn=False),
    },
    effects=[
        Effect("dmg", T(3, 0), when=Trace(3) & On("enemyBurned"), as_teammate="main_only", source="Trace A6"),
        Effect("vuln", P("talent", 3) * STACKS, target="team", source="Talent"),
        Effect("effect_res_pen", 0.10, target="team", when=Eidolon(1) & On("e1EffectResShred"), source="E1"),
    ],
    toggles=[
        Toggle("talentDebuffStacks", "slider", default=3, max=4, text="Firekiss stacks (E6: 4)"),
        Toggle("enemyBurned", default=1, text="Enemy Burned"),
        Toggle("skillDot", default=1, text="Burn from the Skill (else from the Basic ATK)"),
        Toggle("e1EffectResShred", default=1, text="E1: Effect RES reduction"),
        Toggle("e2BurnMultiBoost", default=1, text="E2: Burn multiplier"),
    ],
    rotation=["buff"],
    notes=["As the main character she is scored by her SPD (Fribbels' sort; Fribbels has no combo for her).",
           "Firekiss stacks default to 3 whatever the eidolon (Fribbels: 4 at E6)."],
)
