# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/Fugue.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Fugue. Her Talent turns allies' Toughness reduction on Weakness Broken enemies into Super Break DMG; Skill
122508 is her enhanced Basic ATK in Torrid Scorch. As a teammate she gives Super Break, DEF reduction, Foxian
Prayer (Break Effect, E1 Break Efficiency, E4 Break DMG) and A6's Break Effect stacks."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, T, Tag, Tog, Toggle, Trace

PRAYER = On("foxianPrayer")

DEFINITION = CharacterDef(
    id="1225",
    name="Fugue",
    source="src/lib/conditionals/character/1200/Fugue.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=IfV(On("torridScorch"), P("basic", 0, sid="{id}08"),
                                                                  P("basic", 0)), toughness=10)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("be", T(2, 0), when=Trace(2), as_teammate="main_only", source="Trace A4"),
        Effect("break_eff", 0.50, when=Eidolon(6) & On("e6BreakEfficiency"), as_teammate="main_only", source="E6"),
        Effect("be", P("skill", 1), target="ally", when=PRAYER, source="Skill"),
        Effect("break_eff", 0.50, target="ally", when=Eidolon(1) & PRAYER, source="E1"),
        Effect("dmg", 0.20, target="ally", tags=Tag.BREAK, when=Eidolon(4) & PRAYER & On("e4BreakDmg"), source="E4"),
        Effect("super_break", P("talent", 0), target="team", when=On("superBreakDmg"), source="Talent"),
        Effect("def_pen", P("skill", 3), target="team", when=On("defReduction"), source="Skill"),
        # A6: Break Effect stacks for teammates (+12% each when her Break Effect is 220% or more)
        Effect("be", Tog("weaknessBreakBeStacks") * (T(3, 0) + IfV(On("be220Buff"), T(3, 4))), target="team",
               when=Trace(3), as_teammate="teammate_only", source="Trace A6"),
    ],
    toggles=[
        Toggle("torridScorch", default=1, text="Torrid Scorch (enhanced Basic ATK)"),
        Toggle("foxianPrayer", default=0, teammate_default=1, text="Foxian Prayer on the main character"),
        Toggle("defReduction", default=1, text="Skill: DEF reduction"),
        Toggle("superBreakDmg", default=1, text="Talent: Super Break (enemy Weakness Broken)"),
        Toggle("e4BreakDmg", default=1, text="E4: Break DMG"),
        Toggle("e6BreakEfficiency", default=1, text="E6: Break Efficiency"),
        Toggle("be220Buff", default=1, text="A6: Fugue's Break Effect at 220% (as a teammate)"),
        Toggle("weaknessBreakBeStacks", "slider", default=2, max=2, text="A6: Break Effect stacks (as a teammate)"),
    ],
    rotation=["ult", "basic", "break", "basic", "break", "basic", "break"],
    broken_when=On("superBreakDmg"),
    notes=["As a teammate her Super Break counts only when the enemy is Weakness Broken in the request (or by the "
           "main character's own switch): the engine reads broken_when on the main character only."],
)
