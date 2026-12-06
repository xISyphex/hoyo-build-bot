# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/Jiaoqiu.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Jiaoqiu. Fribbels has no damage combo for him and sorts his builds by Effect Hit Rate, so as the main character he
is scored by his Effect Hit Rate; as a teammate Ashen Roast and his Zone give vulnerability, (E1) DMG and (E6) RES
reduction."""

from ...model import (Ability, CharacterDef, Effect, Eidolon, Hit, IfV, Min, On, P, Scale, T, Tag, Tog, TogAtLeast,
                      Toggle, Trace)

STACKS = Min(Tog("ashenRoastStacks"), IfV(Eidolon(6), 9, 5))
ROAST = TogAtLeast("ashenRoastStacks", 1)

DEFINITION = CharacterDef(
    id="1218",
    name="Jiaoqiu",
    source="src/lib/conditionals/character/1200/Jiaoqiu.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20)]),
        "dot": Ability("dot", [Hit("dot", Tag.DOT, atk=P("talent", 5) + IfV(Eidolon(2) & On("e2Dot"), 3.0),
                                   dot_chance=1.0, when=ROAST, label="Ashen Roast")]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="ehr", ratio=1.0, label="Effect Hit Rate")], turn=False),
    },
    effects=[
        # A4 "Hearth Kindle": ATK + 60% per 15% Effect Hit Rate above 80%, at most 240%
        Effect("atk%", Scale("ehr", T(2, 2), above=T(2, 0), step=T(2, 1), cap=T(2, 3)),
               when=Trace(2) & On("ehrToAtkBoost"), as_teammate="main_only", source="Trace A4"),
        Effect("vuln", P("ult", 2), target="team", tags=Tag.ULT, when=On("ultFieldActive"), source="Ultimate"),
        Effect("vuln", P("talent", 1) + (STACKS - 1) * P("talent", 2), target="team", when=ROAST, source="Talent"),
        Effect("dmg", 0.40, target="team", when=Eidolon(1) & On("e1DmgBoost") & ROAST, source="E1"),
        Effect("res_pen", 0.03 * STACKS, target="team", when=Eidolon(6) & On("e6ResShred"), source="E6"),
    ],
    toggles=[
        Toggle("ashenRoastStacks", "slider", default=5, max=9, text="Ashen Roast stacks (E6: 9)"),
        Toggle("ultFieldActive", default=1, text="Ultimate Zone"),
        Toggle("ehrToAtkBoost", default=1, text="A4: Effect Hit Rate to ATK"),
        Toggle("e1DmgBoost", default=1, text="E1: team DMG against Ashen Roast"),
        Toggle("e2Dot", default=1, text="E2: Ashen Roast DoT multiplier"),
        Toggle("e6ResShred", default=1, text="E6: RES reduction per stack"),
    ],
    rotation=["buff"],
    notes=["As the main character he is scored by his Effect Hit Rate (Fribbels' sort; Fribbels has no combo for "
           "him).", "Ashen Roast stacks default to 5 whatever the eidolon (Fribbels: 9 at E6)."],
)
