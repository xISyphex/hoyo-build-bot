# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1100/Clara.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Clara. Svarog's Counters are Follow-up ATKs; the Ultimate's enhanced Counter adds its multiplier on the main target."""

from ...model import Ability, AshHit, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, T, Tag, Toggle, Trace

DEFINITION = CharacterDef(
    id="1107",
    name="Clara",
    source="src/lib/conditionals/character/1100/Clara.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        # Skill: the hit on every enemy plus the extra hit on a marked one
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0) + IfV(On("talentEnemyMarked"),
                                                                                    P("skill", 1)), toughness=10)]),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("talent", 1) + IfV(On("ultBuff"), P("ult", 1)),
                                   toughness=10, label="Counter")],
                       ashblazing=[AshHit("single", 1.0)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("atk%", 0.30, when=Eidolon(2) & On("e2UltAtkBuff"), as_teammate="main_only", source="E2"),
        # A6 "Revenge": Counter DMG +30%
        Effect("dmg", T(3, 0), tags=Tag.FUA, when=Trace(3), as_teammate="main_only", source="Trace A6"),
    ],
    toggles=[
        Toggle("ultBuff", default=1, text="Ultimate: enhanced Counter"),
        Toggle("talentEnemyMarked", default=1, text="Enemy has a Mark of Counter"),
        Toggle("e2UltAtkBuff", default=1, text="E2: ATK after the Ultimate"),
        Toggle("e4DmgReductionBuff", default=1, text="E4: DMG reduction (not scored)"),
    ],
    rotation=["skill", "fua", "fua", "skill", "fua", "fua"],
    notes=["Her DMG reductions (Talent, Ultimate, E4) do not change the damage score and are not counted.",
           "Fribbels' combo starts with her Ultimate, which deals no damage; it is left out of the rotation."],
)
