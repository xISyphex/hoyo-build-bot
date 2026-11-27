# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1500/Yaoguang.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Yao Guang. 150220 is her Elation Skill. Her Talent's "Great Boon" (an extra Elation hit after every ally attack) is
counted on her own Basic ATK only: the engine cannot add hits to another character's abilities."""

from ...model import (Ability, CharacterDef, Effect, Eidolon, Enemies, Hit, IfV, On, P, Scale, StatAtLeast, T, Tag,
                      TeamHas, Tog, Toggle, Trace)

ELATION_SKILL = "{id}20"
AHA = "1511"
# Faces of Elation (Aeon Aha in the team): Great Boon multiplier +20% (Aha E2: +40%) of its original value
AHA_BOON = IfV(TeamHas(AHA, 2), 1.40, IfV(TeamHas(AHA), 1.20, 1.0))
ZONE = On("skillZoneActive")
# Elation Skill: AoE #2 + #5 bounces of #6 spread over the enemies; E6 doubles the multiplier
ES = (P("elation_skill", 1, sid=ELATION_SKILL)
      + P("elation_skill", 4, sid=ELATION_SKILL) * P("elation_skill", 5, sid=ELATION_SKILL) / Enemies()) \
    * IfV(Eidolon(6) & On("e6Merrymaking"), 2, 1)

DEFINITION = CharacterDef(
    id="1502",
    name="Yao Guang",
    source="src/lib/conditionals/character/1500/Yaoguang.ts",
    abilities={
        "basic": Ability("basic", [
            Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10),
            Hit("elation", Tag.ELATION, element="Physical", elation_scaling=P("talent", 0) * AHA_BOON,
                punchline=Tog("certifiedBangerStacks"), when=On("certifiedBanger"), label="Great Boon"),
        ]),
        "skill": Ability("skill", []),  # deploys the Zone; no damage
        "ult": Ability("ult", [], turn=False),
        "elation_skill": Ability("elation_skill", [
            Hit("elation", Tag.ELATION, elation_scaling=ES, punchline=Tog("punchlineStacks"),
                toughness=20 + 5 * P("elation_skill", 4, sid=ELATION_SKILL) / Enemies()),
        ], turn=True),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cd", T(2, 3), when=Trace(2), as_teammate="main_only", source="Trace A4"),
        # A2: Elation +30% at 120 SPD, +1% per SPD above (200 at most)
        Effect("elation", T(1, 1), when=Trace(1) & On("traceSpdElation") & StatAtLeast("spd", 120),
               as_teammate="main_only", source="Trace A2 (120 SPD)"),
        Effect("elation", Scale("spd", T(1, 3), above=T(1, 0), step=T(1, 2), cap=T(1, 3) * T(1, 4)),
               when=Trace(1) & On("traceSpdElation"), as_teammate="main_only", source="Trace A2 (SPD over 120)"),
        Effect("res_pen", P("ult", 1), target="team", when=On("ultResPenBuff"), source="Ultimate"),
        Effect("vuln", P("elation_skill", 2, sid=ELATION_SKILL), target="team", when=On("woesWhisperVulnerability"),
               source="Woe's Whisper"),
        Effect("def_pen", 0.20, target="team", tags=Tag.ELATION, when=Eidolon(1) & On("e1DefPen"), source="E1"),
        Effect("spd%", 0.12, target="team", when=Eidolon(2) & ZONE & On("e2ZoneSpdBuff"), source="E2"),
        Effect("elation", 0.16, target="team", when=Eidolon(2) & ZONE & On("e2ZoneSpdBuff"), source="E2"),
        Effect("merrymaking", 0.25, target="team", when=Eidolon(6) & On("e6Merrymaking"), source="E6"),
        Effect("final", 0.50, target="team", tags=Tag.ELATION, actions=("elation_skill",),
               when=Eidolon(4) & On("yaoguangAhaInstant"), source="E4"),
        # Skill Zone: allies' Elation + #2 of Yao Guang's Elation (her Elation is an input as a teammate)
        Effect("elation", P("skill", 1) * Tog("teammateElationValue"), target="team", when=ZONE,
               as_teammate="teammate_only", unconvertible=True, source="Skill (Zone)"),
    ],
    toggles=[
        Toggle("punchlineStacks", "slider", default=30, max=200, text="Punchline"),
        Toggle("certifiedBangerStacks", "slider", default=90, max=200, text="Certified Banger Punchline"),
        Toggle("skillZoneActive", default=1, text="Skill Zone"),
        Toggle("ultResPenBuff", default=1, text="Ultimate RES PEN"),
        Toggle("certifiedBanger", default=1, text="Certified Banger"),
        Toggle("yaoguangAhaInstant", default=0, text="Aha's extra turn from her Ultimate"),
        Toggle("woesWhisperVulnerability", default=1, text="Woe's Whisper DMG taken"),
        Toggle("traceSpdElation", default=1, text="A2: SPD to Elation"),
        Toggle("teammateElationValue", "slider", default=1.00, max=5, text="Yao Guang's Elation (as a teammate)"),
        Toggle("e1DefPen", default=1, text="E1: DEF ignore"),
        Toggle("e2ZoneSpdBuff", default=1, text="E2: SPD and Elation"),
        Toggle("e6Merrymaking", default=1, text="E6: Merrymaking"),
    ],
    rotation=["skill", "ult", "elation_skill", "basic", "elation_skill", "basic", "elation_skill"],
    notes=["Great Boon is counted on her own Basic ATK only, not on teammates' attacks.",
           "Faces of Elation counts whenever Aeon Aha is in the team."],
)
