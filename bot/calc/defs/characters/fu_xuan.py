# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/FuXuan.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Fu Xuan. Fribbels sorts her builds by EHP, which the engine does not compute; as the main character she is scored
by her Max HP. As a teammate she gives CRIT Rate, (E1) CRIT DMG and Max HP from her own HP (teammateHPValue)."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, Scale, Tag, Tog, Toggle

SKILL = On("skillActive")

DEFINITION = CharacterDef(
    id="1208",
    name="Fu Xuan",
    source="src/lib/conditionals/character/1200/FuXuan.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, hp=P("basic", 0), toughness=10)]),
        # E6: + 200% of the tally of HP lost (up to 120% of her Max HP)
        "ult": Ability("ult", [Hit("crit", Tag.ULT, hp=P("ult", 0) + IfV(Eidolon(6), 2.0 * Tog("e6TeamHpLostPercent")),
                                   toughness=20)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="hp", ratio=1.0, label="Max HP")], turn=False),
    },
    effects=[
        Effect("cr", P("skill", 4), target="team", when=SKILL, source="Skill"),
        Effect("cd", 0.30, target="team", when=Eidolon(1) & SKILL, source="E1"),
        Effect("hp", Scale("hp", P("skill", 3)), when=SKILL, as_teammate="main_only", source="Skill"),
        Effect("hp", P("skill", 3) * Tog("teammateHPValue"), target="team", when=SKILL, as_teammate="teammate_only",
               unconvertible=True, source="Skill"),
    ],
    toggles=[
        Toggle("skillActive", default=1, text="Matrix of Prescience"),
        Toggle("talentActive", default=1, text="Talent DMG reduction (not scored)"),
        Toggle("e6TeamHpLostPercent", "slider", default=1.2, max=1.2, text="E6: HP lost tally (x her Max HP)"),
        Toggle("teammateHPValue", "slider", default=8000, max=10000, text="Fu Xuan's Max HP (as a teammate)"),
    ],
    rotation=["buff"],
    notes=["As the main character she is scored by Max HP (Fribbels sorts by EHP; DMG reduction is not modelled)."],
)
