# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1400/Phainon.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Phainon. Skills 140808 (enhanced Basic), 140809 (Calamity), 140811 (Foundation) and Talent 140805 are Khaslana's."""

from ...model import (Ability, CharacterDef, Effect, Eidolon, Enemies, Hit, IfV, Not, On, P, T, Tag, TeamPath, Tog,
                      Toggle, Trace)

KHASLANA = On("transformedState")
FOUNDATION = KHASLANA & On("enhancedSkillType")  # 1: Foundation, 0: Calamity
ENH_BASIC = "{id}08"
CALAMITY = "{id}09"
FOUNDATION_SID = "{id}11"
KHASLANA_TALENT = "{id}05"
# Healer or shielder in the team (Fribbels' teamHasSustain)
SUSTAIN = TeamPath("Abundance", 1) | TeamPath("Preservation", 1)

DEFINITION = CharacterDef(
    id="1408",
    name="Phainon",
    source="src/lib/conditionals/character/1400/Phainon.ts",
    abilities={
        "basic": Ability("basic", [
            Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10, when=Not(KHASLANA)),
            Hit("crit", Tag.BASIC, atk=P("basic", 0, sid=ENH_BASIC), toughness=30, when=KHASLANA),
        ], turn=False),
        "skill": Ability("skill", [
            Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20, when=Not(KHASLANA)),
            # Foundation: 26 hits of #2 (#5 in all) on the target when alone, spread over the enemies otherwise
            Hit("crit", Tag.SKILL, atk=P("skill", 4, sid=FOUNDATION_SID) / Enemies(),
                toughness=16 * 3.33333 / Enemies() + 20, true_dmg=IfV(Eidolon(6) & On("e6TrueDmg"), 0.36),
                when=FOUNDATION),
        ], turn=False),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20, when=KHASLANA)]),
        # Calamity's Counter: #1 + #3 instances of #4
        "fua": Ability("fua", [Hit("crit", Tag.SKILL | Tag.FUA,
                                   atk=P("skill", 0, sid=CALAMITY) + P("skill", 2, sid=CALAMITY) * P("skill", 3, sid=CALAMITY),
                                   toughness=15, when=KHASLANA)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cd", P("talent", 0), when=On("cdBuff"), source="Talent"),
        Effect("atk%", T(3, 0) * Tog("atkBuffStacks"), when=Trace(3), source="Trace A6"),
        Effect("dmg", T(2, 0), when=Trace(2) & On("sustainDmgBuff") & SUSTAIN, source="Trace A4"),
        Effect("cd", 0.50, when=Eidolon(1) & On("e1Buffs"), source="E1"),
        Effect("atk%", P("talent", 3, sid=KHASLANA_TALENT), when=KHASLANA, source="Khaslana's Talent"),
        Effect("hp%", P("talent", 4, sid=KHASLANA_TALENT), when=KHASLANA, source="Khaslana's Talent"),
        Effect("res_pen", 0.20, element="Physical", when=KHASLANA & Eidolon(2) & On("e2ResPen"), source="E2"),
        Effect("spd%", 0.15, target="team", when=On("spdBuff"), source="Technique / Talent SPD"),
    ],
    toggles=[
        Toggle("transformedState", default=1, text="Khaslana (transformed)"),
        Toggle("enhancedSkillType", "select", default=1, max=1, text="Enhanced Skill",
               options={0: "Calamity", 1: "Foundation"}),
        Toggle("atkBuffStacks", "slider", default=2, max=2, text="A6: ATK stacks"),
        Toggle("cdBuff", default=1, text="Talent CRIT DMG"),
        Toggle("sustainDmgBuff", default=1, text="A4: healed or shielded by a teammate"),
        Toggle("spdBuff", default=0, text="Team SPD +15%"),
        Toggle("e1Buffs", default=1, text="E1: CRIT DMG"),
        Toggle("e2ResPen", default=1, text="E2: Physical RES PEN"),
        Toggle("e6TrueDmg", default=1, text="E6: True DMG"),
    ],
    rotation=["ult", "skill", "basic", "skill", "basic", "basic", "skill", "basic", "ult"],
    # Fribbels' combo is one turn: START_ULT, Khaslana's extra turns, END_ULT
    notes=["Cyrene's special effect is not modelled.", "Calamity's DMG reduction is not modelled."],
)
