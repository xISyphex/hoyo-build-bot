# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1100/Pela.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Pela. Fribbels has no damage combo for her and sorts her builds by SPD, so as the main character she is scored by
her SPD; as a teammate she gives DEF reduction, Effect Hit Rate and (E4) Ice RES reduction."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, On, P, T, Tag, Toggle, Trace

DEBUFFED = On("enemyDebuffed")
E6_HIT = Hit("additional", Tag.ADDITIONAL, atk=0.40, when=Eidolon(6) & DEBUFFED, label="E6 Additional DMG")

DEFINITION = CharacterDef(
    id="1106",
    name="Pela",
    source="src/lib/conditionals/character/1100/Pela.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10), E6_HIT]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20), E6_HIT]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 3), toughness=20), E6_HIT]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="spd", ratio=1.0, label="SPD")], turn=False),
    },
    effects=[
        Effect("spd%", 0.10, when=Eidolon(2) & On("skillRemovedBuff"), as_teammate="main_only", source="E2"),
        # A6 "Wipe Out": the attack after a dispel
        Effect("dmg", T(3, 0), tags=Tag.BASIC | Tag.SKILL | Tag.ULT, when=Trace(3) & On("skillRemovedBuff"),
               as_teammate="main_only", source="Trace A6"),
        # A2 "Bash": DMG against debuffed enemies
        Effect("dmg", T(1, 0), when=Trace(1) & DEBUFFED, as_teammate="main_only", source="Trace A2"),
        Effect("ehr", T(2, 0), target="team", when=Trace(2) & On("teamEhrBuff"), source="Trace A4"),
        Effect("def_pen", P("ult", 1), target="team", when=On("ultDefPenDebuff"), source="Ultimate"),
        Effect("res_pen", 0.12, target="team", element="Ice", when=Eidolon(4) & On("e4SkillResShred"), source="E4"),
    ],
    toggles=[
        Toggle("teamEhrBuff", default=1, text="A4: team Effect Hit Rate"),
        Toggle("enemyDebuffed", default=1, text="Enemy debuffed"),
        Toggle("skillRemovedBuff", default=0, text="Skill dispelled a buff"),
        Toggle("ultDefPenDebuff", default=1, text="Ultimate: Exposed (DEF reduction)"),
        Toggle("e4SkillResShred", default=1, text="E4: Ice RES reduction"),
    ],
    rotation=["buff"],
    notes=["As the main character she is scored by her SPD (Fribbels' sort; Fribbels has no combo for her)."],
)
