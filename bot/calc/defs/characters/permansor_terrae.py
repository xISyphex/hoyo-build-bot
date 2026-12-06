# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1400/PermansorTerrae.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Dan Heng • Permansor Terrae. As the main character he is scored by the ATK his A2 gives the Bondmate (Fribbels'
support score); as a teammate he buffs the main character, who is the Bondmate."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, On, P, T, Tag, Tog, Toggle, Trace

BONDMATE = On("bondmate")

DEFINITION = CharacterDef(
    id="1414",
    name="Dan Heng • Permansor Terrae",
    source="src/lib/conditionals/character/1400/PermansorTerrae.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20)]),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("ult", 1), toughness=10)]),
        # A2: the Bondmate's ATK + #1 of his ATK
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="atk", ratio=T(1, 0), label="Bondmate ATK buff")],
                        turn=False),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("atk", Tog("sourceAtk") * T(1, 0), target="ally", when=Trace(1) & BONDMATE, as_teammate="teammate_only",
               unconvertible=True, source="Trace A2"),
        Effect("res_pen", 0.18, target="ally", when=Eidolon(1) & BONDMATE & On("e1ResPen"),
               as_teammate="teammate_only", source="E1"),
        Effect("dmg_red", 0.20, target="ally", when=Eidolon(4) & BONDMATE & On("e4DmgReduction"),
               as_teammate="teammate_only", source="E4"),
        Effect("vuln", 0.20, target="team", when=Eidolon(6) & On("e6Buffs"), as_teammate="teammate_only",
               source="E6"),
        Effect("def_pen", 0.12, target="ally", when=Eidolon(6) & On("e6Buffs"), as_teammate="teammate_only",
               source="E6"),
    ],
    toggles=[
        Toggle("bondmate", default=1, text="Bondmate (as a teammate)"),
        Toggle("sourceAtk", "slider", default=3000, max=20000, text="Dan Heng's ATK (as a teammate)"),
        Toggle("e1ResPen", default=1, text="E1: RES PEN"),
        Toggle("e4DmgReduction", default=1, text="E4: DMG reduction"),
        Toggle("e6Buffs", default=1, text="E6: DMG taken and DEF ignore"),
    ],
    rotation=["buff"],
    notes=["Shields, Souldragon's Additional DMG for the Bondmate and Cyrene's special effect are not modelled."],
)
