# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/Bailu.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Bailu. Fribbels scores her by her heals, which the engine does not model (no Outgoing Healing formula); as the
main character she is scored by her SPD, like Luocha. As a teammate she gives Max HP (A2) and (E4) DMG."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, On, P, T, Tag, Tog, Toggle, Trace

DEFINITION = CharacterDef(
    id="1211",
    name="Bailu",
    source="src/lib/conditionals/character/1200/Bailu.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="spd", ratio=1.0, label="SPD")], turn=False),
    },
    effects=[
        Effect("ohb", 0.15, when=Eidolon(2) & On("e2UltHealingBuff"), as_teammate="main_only", source="E2"),
        Effect("hp%", T(1, 0), target="team", when=Trace(1) & On("healingMaxHpBuff"), source="Trace A2"),
        Effect("dmg", 0.10 * Tog("e4SkillHealingDmgBuffStacks"), target="team", when=Eidolon(4), source="E4"),
    ],
    toggles=[
        Toggle("healingMaxHpBuff", default=1, text="A2: Max HP after overhealing"),
        Toggle("talentDmgReductionBuff", default=1, text="A6: DMG reduction (not scored)"),
        Toggle("e2UltHealingBuff", default=1, text="E2: Outgoing Healing"),
        Toggle("e4SkillHealingDmgBuffStacks", "slider", default=0, teammate_default=3, max=3,
               text="E4: DMG stacks from Skill heals"),
    ],
    rotation=["buff"],
    notes=["Her heals are not modelled; as the main character she is scored by SPD."],
)
