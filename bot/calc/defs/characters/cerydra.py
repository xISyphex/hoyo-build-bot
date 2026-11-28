# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1400/Cerydra.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Cerydra. As the main character she is scored by the ATK her Talent gives the Military Merit ally (Fribbels' support
score); as a teammate she buffs the main character, who holds Military Merit."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, Scale, T, Tag, Tog, Toggle, Trace

MERIT = On("militaryMerit")
PEERAGE = On("peerage")

DEFINITION = CharacterDef(
    id="1412",
    name="Cerydra",
    source="src/lib/conditionals/character/1400/Cerydra.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0) + IfV(Eidolon(4) & On("e4UltDmg"), 2.40),
                                   toughness=20)]),
        # Talent: the Military Merit ally's ATK + #2 of Cerydra's ATK
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="atk", ratio=P("talent", 1), label="Military Merit ATK buff")],
                        turn=False),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        # her own buffs
        Effect("cr", T(2, 0), when=Trace(2) & On("crBuff"), as_teammate="main_only", source="Trace A4"),
        Effect("spd", T(3, 1), when=Trace(3) & On("spdBuff"), as_teammate="main_only", source="Trace A6"),
        Effect("cd", Scale("atk", T(1, 2), above=T(1, 0), step=T(1, 1), cap=T(1, 3)), when=Trace(1) & On("atkToCd"),
               as_teammate="main_only", source="Trace A2"),
        Effect("dmg", 1.60, when=Eidolon(2) & On("e2DmgBoost"), as_teammate="main_only", source="E2"),
        Effect("res_pen", 0.20, when=Eidolon(6) & On("e6Buffs"), as_teammate="main_only", source="E6"),
        # what the Military Merit ally (the main character) gets
        Effect("spd", T(3, 1), target="ally", when=Trace(3) & On("spdBuff") & MERIT, as_teammate="teammate_only",
               source="Trace A6"),
        Effect("cd", P("skill", 0), target="ally", tags=Tag.SKILL, when=MERIT & PEERAGE, as_teammate="teammate_only",
               source="Skill (Peerage)"),
        Effect("res_pen", P("skill", 4), target="ally", tags=Tag.SKILL, when=MERIT & PEERAGE,
               as_teammate="teammate_only", source="Skill (Peerage)"),
        Effect("atk", Tog("teammateATKValue") * P("talent", 1), target="ally", when=MERIT, as_teammate="teammate_only",
               unconvertible=True, source="Talent"),
        Effect("def_pen", 0.16, target="ally", when=Eidolon(1) & On("e1DefPen") & MERIT, as_teammate="teammate_only",
               source="E1"),
        Effect("def_pen", 0.20, target="ally", tags=Tag.SKILL, when=Eidolon(1) & On("e1DefPen") & PEERAGE,
               as_teammate="teammate_only", source="E1 (Peerage)"),
        Effect("dmg", 0.40, target="ally", when=Eidolon(2) & On("e2DmgBoost") & MERIT, as_teammate="teammate_only",
               source="E2"),
        Effect("res_pen", 0.20, target="ally", when=Eidolon(6) & On("e6Buffs") & MERIT, as_teammate="teammate_only",
               source="E6"),
    ],
    toggles=[
        Toggle("militaryMerit", default=1, text="Military Merit (as a teammate)"),
        Toggle("peerage", default=1, text="Peerage (as a teammate)"),
        Toggle("teammateATKValue", "slider", default=4000, max=20000, text="Cerydra's ATK (as a teammate)"),
        Toggle("spdBuff", default=1, text="A6: SPD"),
        Toggle("crBuff", default=1, text="A4: CRIT Rate"),
        Toggle("atkToCd", default=1, text="A2: ATK to CRIT DMG"),
        Toggle("e1DefPen", default=1, text="E1: DEF ignore"),
        Toggle("e2DmgBoost", default=1, text="E2: DMG"),
        Toggle("e4UltDmg", default=1, text="E4: Ultimate multiplier"),
        Toggle("e6Buffs", default=1, text="E6: RES PEN"),
    ],
    rotation=["buff"],
    notes=["Cyrene's special effect and the Talent's Additional DMG are not modelled.",
           "As the main character her own ATK buffs are not added before the score is read."],
)
