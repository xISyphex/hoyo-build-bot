# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1400/Cipher.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.
"""Cipher."""

from ...model import (Ability, AshHit, CharacterDef, Effect, Eidolon, Hit, On, P, StatAtLeast, T, Tag, Toggle, Trace)

E4 = Eidolon(4) & On("e4AdditionalDmg")


def e4_additional():
    return Hit("additional", Tag.ADDITIONAL, atk=0.50, when=E4, label="E4 Additional DMG")


DEFINITION = CharacterDef(
    id="1406",
    name="Cipher",
    source="src/lib/conditionals/character/1400/Cipher.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10), e4_additional()]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20), e4_additional()]),
        # the tally's True DMG is not counted (as in Fribbels)
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0) + P("ult", 3), toughness=30), e4_additional()]),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("talent", 0), toughness=20), e4_additional()],
                       ashblazing=[AshHit("single", 0.20), AshHit("single", 0.10), AshHit("single", 0.10),
                                   AshHit("single", 0.60)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("atk%", P("skill", 4), when=On("skillAtkBuff"), source="Skill"),
        Effect("cd", T(3, 1), tags=Tag.FUA, when=Trace(3) & On("fuaCdBoost"), source="Trace A6"),
        # A2: CRIT Rate +25% at 140 SPD, +50% at 170 SPD
        Effect("cr", T(1, 0), when=Trace(1) & On("spdBasedBuffs") & StatAtLeast("spd", 140), source="Trace A2 (140 SPD)"),
        Effect("cr", T(1, 1) - T(1, 0), when=Trace(1) & On("spdBasedBuffs") & StatAtLeast("spd", 170),
               source="Trace A2 (170 SPD)"),
        Effect("atk%", 0.80, when=Eidolon(1) & On("e1AtkBuff"), source="E1"),
        Effect("dmg", 3.50, tags=Tag.FUA, when=Eidolon(6) & On("e6FuaDmg"), source="E6"),
        Effect("vuln", T(3, 0), target="team", when=Trace(3) & On("vulnerability"), source="Trace A6"),
        Effect("vuln", 0.30, target="team", when=Eidolon(2) & On("e2Vulnerability"), source="E2"),
    ],
    toggles=[
        Toggle("vulnerability", default=1, text="A6: DMG taken"),
        Toggle("skillAtkBuff", default=1, text="Skill ATK buff"),
        Toggle("fuaCdBoost", default=1, text="A6: Follow-up CRIT DMG"),
        Toggle("spdBasedBuffs", default=1, text="A2: CRIT Rate from SPD"),
        Toggle("e1AtkBuff", default=1, text="E1: ATK after the Follow-up ATK"),
        Toggle("e2Vulnerability", default=1, text="E2: DMG taken"),
        Toggle("e4AdditionalDmg", default=1, text="E4: Additional DMG"),
        Toggle("e6FuaDmg", default=1, text="E6: Follow-up DMG"),
    ],
    rotation=["ult", "skill", "fua", "skill", "fua", "basic", "fua"],
    notes=["The tally's True DMG is not counted.", "Cyrene's special effect is not modelled."],
)
