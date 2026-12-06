# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1500/Evanescia.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Evanescia. 150520 is her Elation Skill; "fua" is Master Fox's Follow-up ATK (Fribbels' UNIQUE ability)."""

from ...model import (Ability, Call, CharacterDef, Effect, Eidolon, Enemies, EnemiesAtLeast, Hit, IfV, Min, On, P,
                      Scale, T, Tag, TeamHas, Tog, Toggle, Trace)

ELATION_SKILL = "{id}20"
AHA = "1511"
BANGER = On("certifiedBanger")
CB = Tog("certifiedBangerStacks")
# A2: Ultimate bounces + 4 / 2 / 1 against 1 / 2 / 3+ enemies
BOUNCES = P("ult", 1) + IfV(EnemiesAtLeast(3), T(1, 1), IfV(EnemiesAtLeast(2), T(1, 2), T(1, 3)))
# Faces of Elation (Aeon Aha in the team): Ultimate multiplier x1.75 (Aha E2: x2.5), DEF ignore 10% (24%)
AHA_ULT = 1 + IfV(On("ascensionUltActive"), IfV(TeamHas(AHA, 2), 1.50, IfV(TeamHas(AHA), 0.75)))
AHA_DEF_PEN = IfV(TeamHas(AHA, 2), 0.24, IfV(TeamHas(AHA), 0.10))
E1 = Eidolon(1) & On("e1ResPen")
# the Ultimate's Certified Banger is at least her max Energy
ULT_CB = Call(lambda ctx: max(float(ctx.gd.character("1505").get("max_sp", 480)), ctx.toggle("certifiedBangerStacks")),
              "max(Energy, Certified Banger)")

DEFINITION = CharacterDef(
    id="1505",
    name="Evanescia",
    source="src/lib/conditionals/character/1500/Evanescia.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [
            Hit("crit", Tag.SKILL, atk=P("skill", 1), toughness=20),
            Hit("elation", Tag.ELATION, elation_scaling=P("talent", 6), punchline=CB, when=BANGER,
                label="Talent Elation DMG"),
        ]),
        "ult": Ability("ult", [
            Hit("crit", Tag.ULT, atk=(P("ult", 0) + P("ult", 2) * BOUNCES / Enemies()) * AHA_ULT,
                toughness=20 + 5 * BOUNCES / Enemies()),
            Hit("elation", Tag.ELATION, elation_scaling=(P("talent", 5) + P("talent", 7) * BOUNCES / Enemies()) * AHA_ULT,
                punchline=ULT_CB, when=BANGER, label="Talent Elation DMG"),
        ]),
        "elation_skill": Ability("elation_skill", [
            Hit("elation", Tag.ELATION, elation_scaling=P("elation_skill", 1, sid=ELATION_SKILL) * IfV(E1, 2, 1),
                punchline=Tog("punchlineStacks"), toughness=20 * IfV(E1, 2, 1)),
        ]),
        "fua": Ability("fua", [
            Hit("crit", Tag.FUA, atk=P("talent", 0), toughness=10),
            Hit("elation", Tag.ELATION, elation_scaling=P("talent", 1), punchline=CB, when=BANGER,
                label="Master Fox Elation DMG"),
        ]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cr", T(1, 0), when=Trace(1), as_teammate="main_only", source="Trace A2"),
        Effect("elation", Scale("cd", P("talent", 4)), when=On("cdToElation"), as_teammate="main_only",
               source="Talent (CRIT DMG to Elation)"),
        Effect("res_pen", 0.20, when=E1, as_teammate="main_only", source="E1"),
        Effect("cd", 0.36, when=Eidolon(2) & On("e2CritDmg"), as_teammate="main_only", source="E2"),
        Effect("def_pen", 0.15, when=Eidolon(4) & On("e4DefPen"), as_teammate="main_only", source="E4"),
        Effect("def_pen", AHA_DEF_PEN, as_teammate="main_only", source="Faces of Elation"),
        Effect("merrymaking", 0.15 + Min(CB, 1000) / 100 * 0.02, when=Eidolon(6) & On("e6Merrymake"),
               as_teammate="main_only", source="E6"),
        Effect("vuln", T(2, 0), target="team", when=Trace(2) & On("masterFoxVuln"), source="Trace A4"),
    ],
    toggles=[
        Toggle("certifiedBanger", default=1, text="Certified Banger"),
        Toggle("punchlineStacks", "slider", default=30, max=200, text="Punchline"),
        Toggle("certifiedBangerStacks", "slider", default=600, max=1200, text="Certified Banger points"),
        Toggle("ascensionUltActive", default=1, text="Faces of Elation Ultimate bonus"),
        Toggle("cdToElation", default=1, text="Talent: CRIT DMG to Elation"),
        Toggle("masterFoxVuln", default=1, text="A4: Master Fox DMG taken"),
        Toggle("e1ResPen", default=1, text="E1: RES PEN and second Elation Skill"),
        Toggle("e2CritDmg", default=1, text="E2: CRIT DMG"),
        Toggle("e4DefPen", default=1, text="E4: DEF ignore"),
        Toggle("e6Merrymake", default=1, text="E6: Merrymaking"),
    ],
    rotation=["ult", "fua", "skill", "elation_skill", "fua", "ult", "elation_skill", "skill", "fua", "ult",
              "elation_skill"],
    notes=["Faces of Elation counts whenever Aeon Aha is in the team."],
)
