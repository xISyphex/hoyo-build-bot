# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/Yanqing.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Yanqing. Soulsteel Sync's CRIT buffs come from the Talent's params (Fribbels reads them from the Ultimate's
levels, which gives the same numbers at the default levels)."""

from ...model import Ability, AshHit, CharacterDef, Effect, Eidolon, Hit, On, P, T, Tag, Toggle, Trace

SOULSTEEL = On("soulsteelBuffActive")
ULT = On("ultBuffActive")


def extras():
    # A2 "Icing on the Kick" on an Ice-weak target; E1 on a Frozen target (Fribbels adds E1 to the hit's multiplier,
    # the game text calls it Additional DMG)
    return [Hit("additional", Tag.ADDITIONAL, atk=T(1, 0), when=Trace(1) & On("enemyIceWeak"), label="A2 Additional DMG"),
            Hit("additional", Tag.ADDITIONAL, atk=0.60, when=Eidolon(1) & On("e1TargetFrozen"),
                label="E1 Additional DMG")]


DEFINITION = CharacterDef(
    id="1209",
    name="Yanqing",
    source="src/lib/conditionals/character/1200/Yanqing.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10), *extras()]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20), *extras()]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 2), toughness=30), *extras()]),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("talent", 3), toughness=10), *extras()],
                       ashblazing=[AshHit("single", 1.0)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cr", P("ult", 0), when=ULT, as_teammate="main_only", source="Ultimate"),
        Effect("cd", P("ult", 1), when=ULT & SOULSTEEL, as_teammate="main_only", source="Ultimate"),
        Effect("cr", P("talent", 0), when=SOULSTEEL, as_teammate="main_only", source="Talent"),
        Effect("cd", P("talent", 1), when=SOULSTEEL, as_teammate="main_only", source="Talent"),
        Effect("res", T(2, 0), when=Trace(2) & SOULSTEEL, as_teammate="main_only", source="Trace A4"),
        Effect("spd%", T(3, 0), when=Trace(3) & On("critSpdBuff"), as_teammate="main_only", source="Trace A6"),
        Effect("err", 0.10, when=Eidolon(2) & SOULSTEEL, as_teammate="main_only", source="E2"),
        Effect("res_pen", 0.12, element="Ice", when=Eidolon(4) & On("e4CurrentHp80"), as_teammate="main_only",
               source="E4"),
    ],
    toggles=[
        Toggle("ultBuffActive", default=1, text="Ultimate CRIT buff"),
        Toggle("soulsteelBuffActive", default=1, text="Soulsteel Sync"),
        Toggle("critSpdBuff", default=1, text="A6: SPD after a CRIT"),
        Toggle("enemyIceWeak", default=1, text="A2: target has Ice Weakness"),
        Toggle("e1TargetFrozen", default=1, text="E1: target Frozen"),
        Toggle("e4CurrentHp80", default=1, text="E4: HP at 80% or more"),
    ],
    rotation=["ult", "skill", "fua", "skill", "fua", "skill", "skill"],
)
