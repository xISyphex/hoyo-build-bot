# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1500/AeonAha.ts, branch main as of 2026-11-28. Numbers re-pointed to game data params.
"""Aeon ★ Aha. 151120 is the Elation Skill. Other Elation definitions read his Faces of Elation as TeamHas("1511")."""

from ...model import (Ability, CharacterDef, Effect, Eidolon, Enemies, Hit, IfV, On, P, StatAtLeast, T, Tag, Tog,
                      Toggle, Trace)

ELATION_SKILL = "{id}20"
FACES = On("facesOfElation")
# E4: teammates' Certified Banger counts on every Elation hit of his
E4_CB = IfV(Eidolon(4), Tog("e4TeammateCertifiedBangerStacks"))
CB = Tog("certifiedBangerStacks") + E4_CB
PUNCHLINE = Tog("punchlineStacks") + E4_CB
# Elation Skill True DMG: #2 of the DMG dealt (E4: x1.25)
ES_TRUE = P("elation_skill", 1, sid=ELATION_SKILL) * IfV(Eidolon(4), 1.25, 1)

DEFINITION = CharacterDef(
    id="1511",
    name="Aeon ★ Aha",
    source="src/lib/conditionals/character/1500/AeonAha.ts",
    abilities={
        "basic": Ability("basic", [Hit("elation", Tag.ELATION, elation_scaling=P("basic", 0), punchline=CB, toughness=10)]),
        "skill": Ability("skill", [Hit("elation", Tag.ELATION, punchline=CB, toughness=10,
                                       elation_scaling=P("skill", 1) + IfV(Trace(1) & On("traceFuaElationDmg"), T(1, 0)))]),
        "ult": Ability("ult", [Hit("elation", Tag.ELATION, punchline=CB,
                                   elation_scaling=P("ult", 1) + P("ult", 2) * P("ult", 3) / Enemies(),
                                   toughness=20 + 5 * P("ult", 2) / Enemies())]),
        "elation_skill": Ability("elation_skill", [
            Hit("elation", Tag.ELATION, elation_scaling=P("elation_skill", 0, sid=ELATION_SKILL), punchline=PUNCHLINE,
                true_dmg=ES_TRUE, toughness=10),
        ], turn=True),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cr", IfV(Eidolon(2), 0.20, 0.12), when=FACES, as_teammate="main_only", source="Faces of Elation"),
        Effect("def_pen", IfV(Eidolon(2), 0.60, 0.30), when=FACES, as_teammate="main_only", source="Faces of Elation"),
        # A6: Elation +120% at 125 SPD, +150% at 150 SPD
        Effect("elation", T(3, 2), when=Trace(3) & On("traceSpdElation") & StatAtLeast("spd", 125),
               as_teammate="main_only", source="Trace A6 (125 SPD)"),
        Effect("elation", T(3, 3) - T(3, 2), when=Trace(3) & On("traceSpdElation") & StatAtLeast("spd", 150),
               as_teammate="main_only", source="Trace A6 (150 SPD)"),
        Effect("cd", P("talent", 8), target="team", when=On("talentCdBuff"), source="Talent"),
        Effect("merrymaking", 0.15, target="team", tags=Tag.ELATION, when=Eidolon(1) & On("e1Merrymake"), source="E1"),
        # what he gives the main character as a teammate
        Effect("true", ES_TRUE, target="team", tags=Tag.ELATION, actions=("elation_skill",),
               when=On("elationSkillTrueDmg"), as_teammate="teammate_only", source="Elation Skill True DMG"),
        Effect("elation", P("skill", 0), target="ally", when=On("emanatorElationBuff"), as_teammate="teammate_only",
               source="Skill (Emanator of Elation)"),
    ],
    toggles=[
        Toggle("punchlineStacks", "slider", default=30, max=200, text="Punchline"),
        Toggle("certifiedBangerStacks", "slider", default=60, max=200, text="Certified Banger Punchline"),
        Toggle("talentCdBuff", default=1, text="Talent CRIT DMG"),
        Toggle("facesOfElation", default=1, text="Faces of Elation"),
        Toggle("traceFuaElationDmg", default=1, text="A2: Skill extra Elation DMG"),
        Toggle("traceSpdElation", default=1, text="A6: Elation from SPD"),
        Toggle("emanatorElationBuff", default=0, teammate_default=1, text="Emanator of Elation (as a teammate)"),
        Toggle("elationSkillTrueDmg", default=0, teammate_default=1, text="Elation Skill True DMG (as a teammate)"),
        Toggle("e1Merrymake", default=1, text="E1: Merrymaking"),
        Toggle("e4TeammateCertifiedBangerStacks", "slider", default=120, max=600, text="E4: teammates' Certified Banger"),
    ],
    rotation=["ult", "skill", "elation_skill", "skill", "elation_skill", "skill", "elation_skill"],
    notes=["Wishpower, Aha Instant timing and Elation Debt are not modelled (as in Fribbels).",
           "Other characters' Faces of Elation effects count whenever he is in the team, whatever this toggle says."],
)
