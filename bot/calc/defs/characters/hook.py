# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1100/Hook.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Hook. Skill 110909 is the enhanced Skill after her Ultimate; every attack on a Burned target adds the Talent's
Additional DMG."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, Tag, Toggle

BURNED = On("targetBurned")
ENH = On("enhancedSkill")
ENH_SKILL = "{id}09"


def talent():
    return Hit("additional", Tag.ADDITIONAL, atk=P("talent", 0), when=BURNED, label="Talent Additional DMG")


DEFINITION = CharacterDef(
    id="1109",
    name="Hook",
    source="src/lib/conditionals/character/1100/Hook.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10), talent()]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=IfV(ENH, P("skill", 0, sid=ENH_SKILL), P("skill", 0)),
                                       toughness=20), talent()]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=30), talent()]),
        "dot": Ability("dot", [Hit("dot", Tag.DOT, atk=P("skill", 3), dot_chance=1.0, label="Burn")]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("dmg", 0.20, tags=Tag.SKILL, when=Eidolon(1) & ENH, as_teammate="main_only", source="E1"),
        Effect("dmg", 0.20, when=Eidolon(6) & BURNED, as_teammate="main_only", source="E6"),
    ],
    toggles=[
        Toggle("enhancedSkill", default=1, text="Enhanced Skill"),
        Toggle("targetBurned", default=1, text="Target Burned"),
    ],
    rotation=["ult", "skill", "skill", "skill", "skill"],
    notes=["The enhanced Skill switch applies to every Skill of the combo (Fribbels' simple mode)."],
)
