# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1100/Lynx.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Lynx. Fribbels scores her by her heals, which the engine does not model (no Outgoing Healing formula); as the
main character she is scored by her SPD, like Luocha. As a teammate her Survival Response gives the main character
Max HP (and ATK at E4) from her own Max HP, which is an input (teammateHPValue)."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, Scale, Tag, Tog, Toggle

BUFF = On("skillBuff")
HP_RATIO = P("skill", 0) + IfV(Eidolon(6), 0.06)
LYNX_HP = Tog("teammateHPValue")

DEFINITION = CharacterDef(
    id="1110",
    name="Lynx",
    source="src/lib/conditionals/character/1100/Lynx.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, hp=P("basic", 0), toughness=10)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="spd", ratio=1.0, label="SPD")], turn=False),
    },
    effects=[
        # Survival Response on herself: HP + 7.5% (E6: 13.5%) of her HP + 200, and (E4) ATK + 3% of her HP
        Effect("hp", Scale("hp", HP_RATIO), when=BUFF, as_teammate="main_only", source="Skill"),
        Effect("hp", P("skill", 1), when=BUFF, as_teammate="main_only", unconvertible=True, source="Skill"),
        Effect("atk", Scale("hp", 0.03), when=Eidolon(4) & BUFF, as_teammate="main_only", source="E4"),
        # on the main character, from Lynx's HP
        Effect("hp", HP_RATIO * LYNX_HP + P("skill", 1), target="ally", when=BUFF, as_teammate="teammate_only",
               source="Skill"),
        Effect("atk", 0.03 * LYNX_HP, target="ally", when=Eidolon(4) & BUFF, as_teammate="teammate_only",
               source="E4"),
        Effect("res", 0.30, target="ally", when=Eidolon(6) & BUFF, source="E6"),
    ],
    toggles=[
        Toggle("skillBuff", default=1, text="Survival Response"),
        Toggle("teammateHPValue", "slider", default=6000, max=10000, text="Lynx's Max HP (as a teammate)"),
    ],
    rotation=["buff"],
    notes=["Her heals are not modelled; as the main character she is scored by SPD."],
)
