# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1100/Sampo.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Sampo. Wind Shear is counted tickCoefficient times per DoT entry (Fribbels' default 20: five stacks)."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, Tag, Tog, Toggle

EXTRA = Tog("skillExtraHits")

DEFINITION = CharacterDef(
    id="1108",
    name="Sampo",
    source="src/lib/conditionals/character/1100/Sampo.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        # Skill: the first hit and skillExtraHits bounces on the target (4, E1: 5), 5 Toughness per bounce
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 1) * (1 + EXTRA), toughness=10 + 5 * EXTRA)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20)]),
        "dot": Ability("dot", [Hit("dot", Tag.DOT, atk=P("talent", 1) + IfV(Eidolon(6), 0.15), dot_chance=P("talent", 0),
                                   tick=Tog("tickCoefficient"), label="Wind Shear")]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("vuln", P("ult", 1), target="team", tags=Tag.DOT, when=On("targetDotTakenDebuff"), source="Ultimate"),
    ],
    toggles=[
        Toggle("tickCoefficient", "slider", default=20, max=100, text="DoT ticks counted per DoT entry"),
        Toggle("targetDotTakenDebuff", default=1, text="Ultimate: DoT vulnerability"),
        Toggle("skillExtraHits", "slider", default=4, min=1, max=5, text="Skill extra hits on the target (E1: 5)"),
        Toggle("targetWindShear", default=1, text="Target has Wind Shear (A6 DMG reduction, not scored)"),
    ],
    rotation=["ult", "skill", "dot", "skill", "dot", "skill", "dot"],
    notes=["Skill extra hits default to 4 whatever the eidolon (Fribbels: 5 at E1)."],
)
