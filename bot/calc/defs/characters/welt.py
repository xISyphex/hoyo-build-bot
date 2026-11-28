# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1000/WeltB1.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.
"""Welt (reworked kit, Fribbels' 1004b1). Fribbels' Welt.ts for the old kit only has a Basic ATK, so only the reworked
kit is defined. Eidolon numbers come from the Fribbels file (the game data's eidolon text is the old kit's)."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, Scale, T, Tag, Tog, Toggle, Trace

SLOWED = On("enemySlowed")
WEIGHTLESS = On("enemyWeightless")
EXTRA = Tog("skillExtraHits")
JUDGMENT = Trace(2) & On("traceAdditionalDmg")
# Talent: Additional DMG on each hit against a Slowed enemy
TALENT = P("talent", 0)
# E1: Skill and Ultimate on a Weightless enemy: Additional DMG of 40% of the Ultimate's multiplier
E1 = Eidolon(1) & On("e1WeightlessAdditionalDmg") & WEIGHTLESS


def _add(atk, when, label):
    return Hit("additional", Tag.ADDITIONAL, atk=atk, when=when, label=label)


DEFINITION = CharacterDef(
    id="1004b1",
    name="Welt",
    source="src/lib/conditionals/character/1000/WeltB1.ts",
    abilities={
        "basic": Ability("basic", [
            Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10),
            # A4 "Judgment": Additional DMG of 80% of the Basic ATK multiplier
            _add(T(2, 0) * P("basic", 0), JUDGMENT, "A4 Additional DMG"),
            _add(TALENT, SLOWED, "Talent Additional DMG"),
        ]),
        # Skill: the main hit and skillExtraHits bounces on the target (Fribbels: 10 Toughness each)
        "skill": Ability("skill", [
            Hit("crit", Tag.SKILL, atk=P("skill", 0) * (1 + EXTRA), toughness=10 + 10 * EXTRA),
            _add(T(2, 1) * P("skill", 0), JUDGMENT, "A4 Additional DMG"),
            _add(TALENT * (1 + EXTRA), SLOWED, "Talent Additional DMG"),
            _add(0.40 * P("ult", 0), E1, "E1 Additional DMG"),
        ]),
        "ult": Ability("ult", [
            Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20),
            # the Ultimate hits twice, so the Talent triggers twice
            _add(TALENT * 2, SLOWED, "Talent Additional DMG"),
            _add(0.40 * P("ult", 0), E1, "E1 Additional DMG"),
        ]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        # A6 "Punishment": ATK +20% per 10% Effect Hit Rate above 40%, at most 80%
        Effect("atk%", Scale("ehr", T(3, 2), above=T(3, 0), step=T(3, 1), cap=T(3, 3)),
               when=Trace(3) & On("ehrToAtkBoost"), as_teammate="main_only", source="Trace A6"),
        # E6: Skill and Ultimate on a Slowed enemy (not their Additional DMG)
        Effect("cr", 0.30, tags=Tag.SKILL | Tag.ULT, actions=("skill", "ult"),
               when=Eidolon(6) & On("e6SlowedCrCdBoost"), as_teammate="main_only", source="E6"),
        Effect("cd", 0.60, tags=Tag.SKILL | Tag.ULT, actions=("skill", "ult"),
               when=Eidolon(6) & On("e6SlowedCrCdBoost"), as_teammate="main_only", source="E6"),
        # A2 "Retribution": DMG +10% per stack against Weightless enemies
        Effect("dmg", T(1, 0) * Tog("retributionDmgStacks"), target="team", when=Trace(1) & WEIGHTLESS,
               source="Trace A2"),
        Effect("def_pen", P("talent", 1), target="team", when=WEIGHTLESS, source="Talent"),
        Effect("res_pen", 0.30, target="team", when=Eidolon(4) & On("e4WeightlessResPen") & WEIGHTLESS, source="E4"),
    ],
    toggles=[
        Toggle("enemySlowed", default=1, text="Enemy Slowed"),
        Toggle("enemyWeightless", default=1, text="Enemy Weightless"),
        Toggle("retributionDmgStacks", "slider", default=10, max=10, text="A2: Retribution stacks"),
        Toggle("ehrToAtkBoost", default=1, text="A6: Effect Hit Rate to ATK"),
        Toggle("traceAdditionalDmg", default=1, text="A4: Additional DMG"),
        Toggle("skillExtraHits", "slider", default=4, max=4, text="Skill extra hits on the target"),
        Toggle("e1WeightlessAdditionalDmg", default=1, text="E1: Additional DMG on Weightless enemies"),
        Toggle("e4WeightlessResPen", default=1, text="E4: Weightless RES reduction"),
        Toggle("e6SlowedCrCdBoost", default=1, text="E6: CRIT on Slowed enemies"),
    ],
    rotation=["ult", "skill", "skill"],
)
