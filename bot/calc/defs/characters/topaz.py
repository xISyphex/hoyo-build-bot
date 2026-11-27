# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1100/Topaz.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Topaz & Numby. Numby (a summon) deals the Skill and the Talent's Follow-up ATKs with Topaz's ATK; her Basic ATK
counts as a Follow-up ATK (A2). Windfall Bonanza! adds the Ultimate's multiplier and CRIT DMG to Numby's attacks."""

from ...model import (Ability, AshHit, CharacterDef, Effect, Eidolon, Hit, IfV, Memo, On, P, T, Tag, Tog, Toggle,
                      Trace)

ENH = On("numbyEnhancedState")
BONANZA = IfV(ENH, P("ult", 0))
# Fribbels' Ashblazing stacks: 7 hits for a Follow-up ATK, 10 in Windfall Bonanza!
FUA_ASH = [AshHit("single", 1.0)] * 10

DEFINITION = CharacterDef(
    id="1112",
    name="Topaz & Numby",
    source="src/lib/conditionals/character/1100/Topaz.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC | Tag.FUA, atk=P("basic", 0), toughness=10)],
                         ashblazing=[AshHit("single", 1.0)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL | Tag.FUA, atk=P("skill", 0) + BONANZA, toughness=20,
                                       entity="memo", scale="self", label="skill (Numby)")], ashblazing=FUA_ASH),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("talent", 1) + BONANZA, toughness=20, entity="memo",
                                   scale="self", label="fua (Numby)")], ashblazing=FUA_ASH),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cd", P("ult", 1), target="memo", when=ENH, as_teammate="main_only", source="Ultimate"),
        Effect("res_pen", 0.10, target="memo", element="Fire", when=Eidolon(6), as_teammate="main_only",
               source="E6"),
        # A4 "Financial Turmoil": DMG against enemies with Fire Weakness
        Effect("dmg", T(2, 0), target="self+memo", when=Trace(2) & On("enemyFireWeak"), as_teammate="main_only",
               source="Trace A4"),
        Effect("vuln", P("skill", 1), target="team", tags=Tag.FUA, when=On("enemyProofOfDebtDebuff"),
               source="Skill"),
        Effect("cd", 0.25 * Tog("e1DebtorStacks"), target="team", tags=Tag.FUA,
               when=Eidolon(1) & On("enemyProofOfDebtDebuff"), source="E1"),
    ],
    toggles=[
        Toggle("enemyProofOfDebtDebuff", default=1, text="Proof of Debt on the target"),
        Toggle("numbyEnhancedState", default=1, text="Windfall Bonanza!"),
        Toggle("e1DebtorStacks", "slider", default=2, max=2, text="E1: Debtor stacks"),
        Toggle("enemyFireWeak", default=1, text="A4: target has Fire Weakness"),
    ],
    rotation=["basic", "fua", "fua", "skill", "fua", "basic", "fua", "basic", "fua"],
    memo=Memo("Numby", atk_scale=1.0, hp_scale=1.0, def_scale=1.0, spd_flat=80, summon=True),
    notes=["Ashblazing Grand Duke stacks are counted for Windfall Bonanza!'s 10 hits (Fribbels: 7 without it).",
           "Her Basic ATK always counts as a Follow-up ATK (A2), as in Fribbels.",
           "A4 needs the target's Fire Weakness, which is a switch here."],
)
