# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/8000/TrailblazerElation.ts, branch main as of 2026-11-28. Numbers re-pointed to game
# data params.
"""Trailblazer (Elation). Her Skill adds a Talent Elation hit using the highest "Certified Banger"; her Elation Skill
is 8 random bounces plus a hit split over all enemies. A2 converts ATK above 1000 into Elation. As a teammate she
gives one ally the Ultimate's CRIT DMG and (E2) Elation, and the team (E4) vulnerability."""

from dataclasses import replace

from ...model import Ability, CharacterDef, Effect, Eidolon, Enemies, Hit, On, P, Scale, T, Tag, Tog, Toggle, Trace

ELATION_SID = "{id}20"
# bounces spread over the enemies, the last hit split evenly over them (Fribbels: the same, per enemy)
ELATION_SCALING = (P("elation_skill", 0, ELATION_SID) * P("elation_skill", 1, ELATION_SID)
                   + P("elation_skill", 2, ELATION_SID)) / Enemies()

_BASE = CharacterDef(
    id="8009",
    name="Trailblazer (Elation)",
    source="src/lib/conditionals/character/8000/TrailblazerElation.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, "Lightning", atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [
            Hit("crit", Tag.SKILL, "Lightning", atk=P("skill", 0), toughness=20),
            Hit("elation", Tag.ELATION, "Lightning", elation_scaling=P("talent", 2),
                punchline=Tog("certifiedBangerStacks"), when=On("certifiedBanger"), label="skill (Talent Elation)"),
        ]),
        "elation_skill": Ability("elation_skill", [
            Hit("elation", Tag.ELATION, "Lightning", elation_scaling=ELATION_SCALING, punchline=Tog("punchlineStacks"),
                toughness=20),
        ]),
        "ult": Ability("ult", []),
        "break": Ability("break", [Hit("break", Tag.BREAK, "Lightning")]),
    },
    effects=[
        Effect("cr", T(2, 0), when=Trace(2), as_teammate="main_only", source="Trace A4"),
        Effect("cd", 1.00, when=Eidolon(6) & On("e6CritDmg"), as_teammate="main_only", source="E6"),
        Effect("elation", Scale("atk", T(1, 2), above=T(1, 0), step=T(1, 1), cap=T(1, 3)),
               when=Trace(1) & On("atkToElation"), as_teammate="main_only", source="Trace A2"),
        Effect("cd", P("ult", 0), target="ally", when=On("ultCdBuff"), source="Ultimate"),
        Effect("elation", 0.12, target="ally", when=Eidolon(2) & On("e2UltElation"), source="E2"),
        Effect("vuln", 0.10, target="team", when=Eidolon(4) & On("e4Vulnerability"), source="E4"),
    ],
    toggles=[
        Toggle("certifiedBanger", default=1, text='Talent: holds "Certified Banger" (Skill Elation hit)'),
        Toggle("certifiedBangerStacks", "slider", default=60, max=200, text='Highest "Certified Banger" among allies'),
        Toggle("punchlineStacks", "slider", default=30, max=100, text="Punchline points"),
        Toggle("ultCdBuff", default=0, teammate_default=1, text="Ultimate: CRIT DMG for one ally"),
        Toggle("atkToElation", default=1, text="A2: Elation from ATK"),
        Toggle("e2UltElation", default=0, teammate_default=1, text="E2: Ultimate Elation for one ally"),
        Toggle("e4Vulnerability", default=1, text="E4: vulnerability after the Elation Skill"),
        Toggle("e6CritDmg", default=1, text="E6: CRIT DMG after the Elation Skill"),
    ],
    rotation=["ult", "skill", "elation_skill", "skill", "skill"],
    notes=["The Path of Elation ascension (Aeon Aha's \"Plot Armor\" extra Elation Skill and the bigger, team-wide "
           "Ultimate CRIT DMG) is a beta mechanic in Fribbels and is not modelled; the rotation leaves out its "
           "extra Elation Skill."],
)

DEFINITIONS = [_BASE, replace(_BASE, id="8010")]
