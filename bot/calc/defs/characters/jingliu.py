# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/JingliuB1.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Jingliu (reworked kit, Fribbels' 1212b1). Skill 1121209 is Moon On Glacial River, the enhanced Skill of Spectral
Transmigration. Eidolon numbers come from the Fribbels file (the game data's eidolon text is the old kit's)."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, T, Tag, Tog, Toggle, Trace

ENH = On("talentEnhancedState")
E1 = Eidolon(1) & On("e1Buffs")

DEFINITION = CharacterDef(
    id="1212b1",
    name="Jingliu",
    source="src/lib/conditionals/character/1200/JingliuB1.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, hp=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, hp=IfV(ENH, P("skill", 0, sid="{v}{id}09"), P("skill", 0))
                                       + IfV(E1 & ENH, 0.80), toughness=20)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, hp=P("ult", 0) + IfV(E1, 0.80), toughness=20)], turn=False),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cr", P("talent", 6), when=ENH, as_teammate="main_only", source="Talent"),
        Effect("cd", P("talent", 2) * Tog("moonlightStacks"), as_teammate="main_only", source="Talent"),
        Effect("cd", 0.20 * Tog("moonlightStacks"), when=Eidolon(4) & On("e4MoonlightCdBuff"), as_teammate="main_only",
               source="E4"),
        Effect("res", T(1, 0), when=Trace(1) & ENH, as_teammate="main_only", source="Trace A2"),
        Effect("dmg", T(1, 1), tags=Tag.ULT, when=Trace(1) & ENH, as_teammate="main_only", source="Trace A2"),
        Effect("def_pen", T(3, 0), when=Trace(3) & On("maxSyzygyDefPen"), as_teammate="main_only", source="Trace A6"),
        Effect("cd", 0.36, when=E1, as_teammate="main_only", source="E1"),
        Effect("dmg", 0.80, tags=Tag.SKILL, when=Eidolon(2) & ENH & On("e2SkillDmgBuff"), as_teammate="main_only",
               source="E2"),
        Effect("res_pen", 0.30, element="Ice", when=Eidolon(6) & On("e6ResPen"), as_teammate="main_only",
               source="E6"),
    ],
    toggles=[
        Toggle("talentEnhancedState", default=1, text="Spectral Transmigration"),
        Toggle("maxSyzygyDefPen", default=1, text="A6: DEF ignore at max Syzygy"),
        Toggle("moonlightStacks", "slider", default=5, max=5, text="Moonlight stacks"),
        Toggle("e1Buffs", default=1, text="E1: CRIT DMG and extra multiplier"),
        Toggle("e2SkillDmgBuff", default=1, text="E2: enhanced Skill DMG"),
        Toggle("e4MoonlightCdBuff", default=1, text="E4: CRIT DMG per Moonlight stack"),
        Toggle("e6ResPen", default=1, text="E6: Ice RES PEN"),
    ],
    rotation=["ult", "skill", "skill", "skill", "ult", "skill", "skill"],
)
