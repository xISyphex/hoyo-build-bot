# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1100/Serval.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Serval. Every attack on a Shocked target adds the Talent's Additional DMG."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, On, P, T, Tag, Toggle, Trace

SHOCKED = On("targetShocked")


def talent():
    return Hit("additional", Tag.ADDITIONAL, atk=P("talent", 0), when=SHOCKED, label="Talent Additional DMG")


DEFINITION = CharacterDef(
    id="1103",
    name="Serval",
    source="src/lib/conditionals/character/1100/Serval.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10), talent()]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20), talent()]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20), talent()]),
        "dot": Ability("dot", [Hit("dot", Tag.DOT, atk=P("skill", 4), dot_chance=1.0)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("atk%", T(3, 0), when=Trace(3) & On("enemyDefeatedBuff"), as_teammate="main_only", source="Trace A6"),
        Effect("dmg", 0.30, when=Eidolon(6) & SHOCKED, as_teammate="main_only", source="E6"),
    ],
    toggles=[
        Toggle("targetShocked", default=1, text="Target Shocked"),
        Toggle("enemyDefeatedBuff", default=1, text="A6: ATK after defeating an enemy"),
    ],
    rotation=["ult", "skill", "skill"],
)
