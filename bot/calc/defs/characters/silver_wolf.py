# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1000/SilverWolfB1.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.
"""Silver Wolf (reworked kit, Fribbels' 1006b1). Fribbels' SilverWolf.ts for the old kit only has a Basic ATK, so only
the reworked kit is defined. Eidolon numbers come from the Fribbels file (the game data's eidolon text is the old
kit's)."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, On, P, Scale, T, Tag, Tog, Toggle, Trace

DEBUFFS = Tog("targetDebuffs")

DEFINITION = CharacterDef(
    id="1006b1",
    name="Silver Wolf",
    source="src/lib/conditionals/character/1000/SilverWolfB1.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20)]),
        "ult": Ability("ult", [
            Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20),
            # E4: Additional DMG of 20% ATK per debuff on the target
            Hit("additional", Tag.ADDITIONAL, atk=0.20 * DEBUFFS, when=Eidolon(4), label="E4 Additional DMG"),
        ]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        # A6 "Side Note": ATK +10% per 10% Effect Hit Rate, at most 50%
        Effect("atk%", Scale("ehr", T(3, 1), step=T(3, 0), cap=T(3, 2)), when=Trace(3) & On("ehrToAtkConversion"),
               as_teammate="main_only", source="Trace A6"),
        Effect("dmg", 0.20 * DEBUFFS, when=Eidolon(6), as_teammate="main_only", source="E6"),
        # Skill: RES reduction of the implanted Weakness, and the All-Type RES reduction
        Effect("res_pen", P("skill", 3), target="team", when=On("skillWeaknessResShredDebuff"), source="Skill"),
        Effect("res_pen", P("skill", 5), target="team", when=On("skillResShredDebuff"), source="Skill"),
        Effect("def_pen", P("ult", 2), target="team", when=On("ultDefShredDebuff"), source="Ultimate"),
        Effect("def_pen", P("talent", 1), target="team", when=On("talentDefShredDebuff"), source="Talent"),
        Effect("vuln", 0.20, target="team", when=Eidolon(2) & On("e2Vulnerability"), source="E2"),
    ],
    toggles=[
        Toggle("ehrToAtkConversion", default=1, text="A6: Effect Hit Rate to ATK"),
        Toggle("skillWeaknessResShredDebuff", default=0, text="Skill: implanted Weakness RES reduction"),
        Toggle("skillResShredDebuff", default=1, text="Skill: All-Type RES reduction"),
        Toggle("talentDefShredDebuff", default=1, text="Talent: DEF reduction Bug"),
        Toggle("ultDefShredDebuff", default=1, text="Ultimate: DEF reduction"),
        Toggle("targetDebuffs", "slider", default=5, max=5, text="Debuffs on the target"),
        Toggle("e2Vulnerability", default=1, text="E2: vulnerability"),
    ],
    rotation=["ult"],
    notes=["As the main character she is scored by her Ultimate (Fribbels' sort); Fribbels has no combo for her."],
)
