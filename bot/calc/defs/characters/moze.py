# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/Moze.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Moze. Each of his attacks on Prey adds the Talent's Additional DMG; his Ultimate counts as a Follow-up ATK (A6)."""

from ...model import Ability, AshHit, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, T, Tag, Toggle, Trace

PREY = On("preyMark")


def prey():
    return Hit("additional", Tag.ADDITIONAL, atk=P("talent", 0), when=PREY, label="Talent Additional DMG")


DEFINITION = CharacterDef(
    id="1223",
    name="Moze",
    source="src/lib/conditionals/character/1200/Moze.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10), prey()]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20), prey()]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT | Tag.FUA, atk=P("ult", 0), toughness=30), prey()],
                       ashblazing=[AshHit("single", 1.0)]),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("talent", 2) + IfV(Eidolon(6) & On("e6MultiplierIncrease"),
                                                                               0.25), toughness=10), prey()],
                       ashblazing=[AshHit("single", 0.08)] * 5 + [AshHit("single", 0.60)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("dmg", 0.30, when=Eidolon(4) & On("e4DmgBuff"), as_teammate="main_only", source="E4"),
        Effect("vuln", T(3, 0), target="team", tags=Tag.FUA, when=Trace(3) & PREY, source="Trace A6"),
        Effect("cd", 0.40, target="team", when=Eidolon(2) & PREY & On("e2CdBoost"), source="E2"),
    ],
    toggles=[
        Toggle("preyMark", default=1, text="Target is Prey"),
        Toggle("e2CdBoost", default=1, text="E2: CRIT DMG against Prey"),
        Toggle("e4DmgBuff", default=1, text="E4: DMG after the Ultimate"),
        Toggle("e6MultiplierIncrease", default=1, text="E6: Follow-up multiplier"),
    ],
    rotation=["skill", "ult", "fua", "fua", "fua"],
)
