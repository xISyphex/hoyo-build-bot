# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/Hanya.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Hanya. Fribbels has no damage combo for her and sorts her builds by SPD, so as the main character she is scored by
her SPD (with her Ultimate on herself). As a teammate her Ultimate gives the main character SPD from her own SPD
(teammateSPDValue) and ATK; Burden gives the team DMG and ATK."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, Scale, T, Tag, Tog, Toggle, Trace

ULT = On("ultBuff")

DEFINITION = CharacterDef(
    id="1215",
    name="Hanya",
    source="src/lib/conditionals/character/1200/Hanya.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="spd", ratio=1.0, label="SPD")], turn=False),
    },
    effects=[
        Effect("spd%", 0.20, when=Eidolon(2) & On("e2SkillSpdBuff"), as_teammate="main_only", source="E2"),
        Effect("spd", Scale("spd", P("ult", 2)), when=ULT, as_teammate="main_only", source="Ultimate"),
        Effect("spd", P("ult", 2) * Tog("teammateSPDValue"), target="ally", when=ULT, as_teammate="teammate_only",
               unconvertible=True, source="Ultimate"),
        Effect("atk%", P("ult", 0), target="ally", when=ULT, as_teammate="teammate_only", source="Ultimate"),
        Effect("atk%", T(1, 0), target="team", when=Trace(1) & On("burdenAtkBuff"), source="Trace A2"),
        Effect("dmg", P("talent", 0) + IfV(Eidolon(6), 0.10), target="team", tags=Tag.BASIC | Tag.SKILL | Tag.ULT,
               when=On("targetBurdenActive"), source="Talent"),
    ],
    toggles=[
        Toggle("ultBuff", default=1, text="Ultimate SPD and ATK buff"),
        Toggle("targetBurdenActive", default=1, text="Target has Burden"),
        Toggle("burdenAtkBuff", default=1, text="A2: ATK after Burden's Skill Point recovery"),
        Toggle("e2SkillSpdBuff", default=0, text="E2: SPD after the Skill"),
        Toggle("teammateSPDValue", "slider", default=160, max=300, text="Hanya's SPD (as a teammate)"),
    ],
    rotation=["buff"],
    notes=["As the main character she is scored by her SPD (Fribbels' sort; Fribbels has no combo for her)."],
)
