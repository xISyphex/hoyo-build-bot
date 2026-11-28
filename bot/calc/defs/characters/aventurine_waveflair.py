# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1500/AventurineWaveflair.ts, branch main as of 2026-11-28. Numbers re-pointed to game data params.
"""Aventurine • Waveflair. 151320 is his Elation Skill "Cheers! To Summer's Blaze", 151321 the enhanced "All In!";
"cheers" is the Talent's Cheers! with a fixed 20 Punchline (Fribbels' UNIQUE ability)."""

from ...model import (Ability, CharacterDef, Effect, Eidolon, Enemies, Hit, IfV, On, P, Scale, StatAtLeast, T, Tag,
                      TeamHas, TeamPath, Tog, Toggle, Trace)

CHEERS = "{id}20"
ALL_IN = "{id}21"
AHA = "1511"
OTHER_ELATION = TeamPath("Elation", 2)
AHA_ONLY = TeamHas(AHA) & ~TeamPath("Elation", 3)  # Aeon Aha is his only Elation teammate (Faces of Elation)
# A4 solo-Elation branch: his Elation Skill also counts as a Follow-up ATK
SOLO = ~OTHER_ELATION | AHA_ONLY
CB = Tog("certifiedBangerStacks")
ENH = On("enhancedElationSkill")
FERVOR = IfV(ENH, Tog("fervorStacks"))
BOUNCES = P("elation_skill", 1, sid=CHEERS)
CHEERS_SCALING = P("elation_skill", 0, sid=CHEERS) + BOUNCES * P("elation_skill", 2, sid=CHEERS) / Enemies()
ES_SCALING = CHEERS_SCALING + FERVOR * P("elation_skill", 1, sid=ALL_IN) / Enemies()
ES_TOUGHNESS = IfV(ENH, 20 + 5 * (BOUNCES + FERVOR) / Enemies(), 10 + 3.33 * BOUNCES / Enemies())
CHEERS_TOUGHNESS = 10 + 3.33 * BOUNCES / Enemies()


def elation(scaling, punchline, toughness):
    return [Hit("elation", Tag.ELATION | Tag.FUA, elation_scaling=scaling, punchline=punchline, toughness=toughness,
                when=SOLO),
            Hit("elation", Tag.ELATION, elation_scaling=scaling, punchline=punchline, toughness=toughness,
                when=~SOLO)]


def banger(scaling):
    return Hit("elation", Tag.ELATION, elation_scaling=scaling, punchline=CB, when=On("certifiedBanger"),
               label="Talent Elation DMG")


DEFINITION = CharacterDef(
    id="1513",
    name="Aventurine • Waveflair",
    source="src/lib/conditionals/character/1500/AventurineWaveflair.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=10), banger(P("talent", 1))]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20), banger(P("talent", 2))]),
        "elation_skill": Ability("elation_skill", elation(ES_SCALING, Tog("punchlineStacks"), ES_TOUGHNESS), turn=True),
        "cheers": Ability("cheers", elation(CHEERS_SCALING, P("talent", 4), CHEERS_TOUGHNESS), turn=True,
                          name="Cheers! (Talent)"),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("spd%", P("ult", 3), when=On("ultSpdBuff"), as_teammate="main_only", source="Ultimate"),
        Effect("elation", T(2, 0), when=Trace(2) & OTHER_ELATION, as_teammate="main_only", source="Trace A4"),
        Effect("cd", T(3, 0), when=Trace(3), as_teammate="main_only", source="Trace A6"),
        Effect("res_pen", 0.24, when=Eidolon(1) & On("e1ResPen"), as_teammate="main_only", source="E1"),
        Effect("merrymaking", 0.25, when=Eidolon(6) & On("e6Merrymaking"), as_teammate="main_only", source="E6"),
        # A2: Elation +30% at 140 SPD, +1% per SPD above (200 at most)
        Effect("elation", T(1, 1), when=Trace(1) & On("spdElationConversion") & StatAtLeast("spd", 140),
               as_teammate="main_only", source="Trace A2 (140 SPD)"),
        Effect("elation", Scale("spd", T(1, 3), above=T(1, 0), step=T(1, 2), cap=T(1, 3) * T(1, 4)),
               when=Trace(1) & On("spdElationConversion"), as_teammate="main_only", source="Trace A2 (SPD over 140)"),
        Effect("elation", T(2, 4), target="team", when=Trace(2) & OTHER_ELATION, source="Trace A4 (team)"),
        Effect("cd", T(3, 1), target="team", when=Trace(3) & On("traceCdBuff"), source="Trace A6 (team)"),
        Effect("def_pen", 0.18, target="team", when=Eidolon(4) & On("e4DefPen"), source="E4"),
        # Faces of Elation with Aha as the only other Elation ally: team SPD +15% (Aha E2: +25%)
        Effect("spd%", IfV(TeamHas(AHA, 2), 0.25, 0.15), target="team", when=AHA_ONLY & TeamPath("Elation", 2),
               source="Faces of Elation"),
    ],
    toggles=[
        Toggle("ultSpdBuff", default=1, text="Ultimate SPD"),
        Toggle("certifiedBanger", default=1, text="Certified Banger"),
        Toggle("certifiedBangerStacks", "slider", default=60, max=200, text="Certified Banger Punchline"),
        Toggle("punchlineStacks", "slider", default=30, max=200, text="Punchline"),
        Toggle("enhancedElationSkill", default=1, text="All In! (enhanced Elation Skill)"),
        Toggle("fervorStacks", "slider", default=30, max=50, text="Fervor (30, E2: 50)"),
        Toggle("spdElationConversion", default=1, text="A2: SPD to Elation"),
        Toggle("traceCdBuff", default=1, text="A6: team CRIT DMG"),
        Toggle("e1ResPen", default=1, text="E1: RES PEN"),
        Toggle("e4DefPen", default=1, text="E4: DEF ignore"),
        Toggle("e6Merrymaking", default=1, text="E6: Merrymaking"),
    ],
    rotation=["ult", "skill", "elation_skill", "skill", "elation_skill", "cheers"],
    notes=["Fervor defaults to Fribbels' E0 value (30; E2+: 50)."],
)
