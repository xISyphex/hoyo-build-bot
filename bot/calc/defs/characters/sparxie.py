# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1500/Sparxie.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Sparxie. 150109 is "Engagement Farming", 150120 her Elation Skill."""

from ...model import (Ability, CharacterDef, Effect, Eidolon, Enemies, Hit, IfV, Min, On, P, Scale, T, Tag, TeamHas,
                      Tog, Toggle, Trace)

ENGAGEMENT = "{id}09"
ELATION_SKILL = "{id}20"
AHA = "1511"
# Faces of Elation (Aeon Aha in the team; Fribbels' getAhaAscension): Elation Skill x1.5 (Aha E2: x2.2), DEF ignore
AHA_MULT = IfV(TeamHas(AHA, 2), 2.20, IfV(TeamHas(AHA), 1.50, 1.0))
AHA_DEF_PEN = IfV(TeamHas(AHA, 2), 0.20, IfV(TeamHas(AHA), 0.15))
ENH = On("enhancedBasic")
STACKS = IfV(ENH, Tog("engagementFarmingStacks"))
BANGER = On("certifiedBanger")
# Elation Skill: AoE + 20 bounces (E6: + 1 per Punchline, 20 more at most) spread over the enemies
BOUNCES = 20 + IfV(Eidolon(6) & On("e6ResPen"), Min(20, Tog("punchlineStacks")))

DEFINITION = CharacterDef(
    id="1501",
    name="Sparxie",
    source="src/lib/conditionals/character/1500/Sparxie.ts",
    abilities={
        "basic": Ability("basic", [
            Hit("crit", Tag.BASIC, atk=P("basic", 0) + P("skill", 3, sid=ENGAGEMENT) * STACKS, toughness=10),
            Hit("elation", Tag.ELATION, elation_scaling=P("talent", 2) + P("talent", 3) * STACKS / Enemies(),
                punchline=Tog("certifiedBangerStacks"), toughness=5, when=ENH & BANGER, label="Talent Elation DMG"),
        ]),
        "ult": Ability("ult", [
            Hit("crit", Tag.ULT, atk=P("ult", 1), elation_atk=P("ult", 2), toughness=20),
            Hit("elation", Tag.ELATION, elation_scaling=P("talent", 1), punchline=Tog("certifiedBangerStacks"),
                when=BANGER, label="Talent Elation DMG"),
        ]),
        "elation_skill": Ability("elation_skill", [
            Hit("elation", Tag.ELATION, punchline=Tog("punchlineStacks"),
                elation_scaling=(P("elation_skill", 1, sid=ELATION_SKILL)
                                 + BOUNCES * P("elation_skill", 0, sid=ELATION_SKILL) / Enemies()) * AHA_MULT,
                toughness=6.67 + 1.67 * BOUNCES / Enemies()),
        ], turn=True),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("elation", Scale("atk", T(1, 2), above=T(1, 0), step=T(1, 1), cap=T(1, 3)),
               when=Trace(1) & On("atkToElation"), as_teammate="main_only", source="Trace A2"),
        Effect("cd", 0.10 * Tog("e2ThrillStacks"), when=Eidolon(2), as_teammate="main_only", source="E2"),
        Effect("elation", 0.36, when=Eidolon(4) & On("e4UltElation"), as_teammate="main_only", source="E4"),
        Effect("res_pen", 0.20, when=Eidolon(6) & On("e6ResPen"), as_teammate="main_only", source="E6"),
        Effect("cd", Min(T(3, 0) * Tog("punchlineStacks"), T(3, 1)), target="team",
               when=Trace(3) & On("punchlineCritDmg"), source="Trace A6"),
        Effect("res_pen", Min(0.015 * Tog("punchlineStacks"), 0.15), target="team",
               when=Eidolon(1) & On("e1PunchlineResPen"), source="E1"),
        Effect("def_pen", AHA_DEF_PEN, target="team", source="Faces of Elation"),
    ],
    toggles=[
        Toggle("enhancedBasic", default=1, text="Enhanced Basic ATK"),
        Toggle("punchlineStacks", "slider", default=30, max=200, text="Punchline"),
        Toggle("certifiedBangerStacks", "slider", default=60, max=200, text="Certified Banger Punchline"),
        Toggle("engagementFarmingStacks", "slider", default=20, max=20, text="Engagement Farming triggers"),
        Toggle("certifiedBanger", default=1, text="Certified Banger"),
        Toggle("atkToElation", default=1, text="A2: ATK to Elation"),
        Toggle("punchlineCritDmg", default=1, text="A6: CRIT DMG from Punchline"),
        Toggle("e1PunchlineResPen", default=1, text="E1: RES PEN from Punchline"),
        Toggle("e2ThrillStacks", "slider", default=4, max=4, text="E2: Thrill CRIT DMG stacks"),
        Toggle("e4UltElation", default=1, text="E4: Elation after the Ultimate"),
        Toggle("e6ResPen", default=1, text="E6: RES PEN and extra bounces"),
    ],
    rotation=["ult", "basic", "elation_skill", "basic", "elation_skill"],
    notes=["Punchline defaults are Fribbels' at E0 (30 / 60; E1 +5, E2 +4, E4 +5): raise them for higher eidolons.",
           "Faces of Elation counts whenever Aeon Aha is in the team; Yao Guang's Punchline override is not modelled."],
)
