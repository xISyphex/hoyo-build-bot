# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/HuohuoB1.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Huohuo (reworked kit, Fribbels' 1217b1). Fribbels scores her by her heals, which the engine does not model (no
Outgoing Healing formula); as the main character she is scored by her SPD, like Luocha. As a teammate she gives
ATK (Ultimate, and A4 to a main character with 160 or more Max Energy), SPD (E1) and DMG (E6). Eidolon numbers
come from the Fribbels file (the game data's eidolon text is the old kit's)."""

from ...model import Ability, Call, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, T, Tag, Toggle, Trace

ULT = On("ultBuff")


def _main_energy_at_least_a4(ctx) -> float:
    """1 when the main character's Max Energy reaches A4's threshold (160)."""
    need = ctx.trace_param(2, 1)
    return 1.0 if need and ctx.gd.character(ctx.team.main_id).get("max_sp", 0) >= need else 0.0


DEFINITION = CharacterDef(
    id="1217b1",
    name="Huohuo",
    source="src/lib/conditionals/character/1200/HuohuoB1.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, hp=P("basic", 0), toughness=10)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="spd", ratio=1.0, label="SPD")], turn=False),
    },
    effects=[
        Effect("ohb", 0.20, when=Eidolon(1) & On("skillBuff"), as_teammate="main_only", source="E1"),
        Effect("atk%", P("ult", 1), target="team", when=ULT, source="Ultimate"),
        Effect("atk%", T(2, 2) * Call(_main_energy_at_least_a4, "main character's Max Energy >= 160"),
               target="team", when=Trace(2) & ULT, source="Trace A4"),
        Effect("spd%", 0.12, target="team", when=Eidolon(1) & On("skillBuff"), source="E1"),
        Effect("dmg", 0.50, target="team", when=Eidolon(6) & On("e6DmgBuff"), source="E6"),
    ],
    toggles=[
        Toggle("ultBuff", default=1, text="Ultimate ATK buff"),
        Toggle("skillBuff", default=1, text="E1: Divine Provision SPD and Outgoing Healing"),
        Toggle("e6DmgBuff", default=1, text="E6: DMG after her heal"),
    ],
    rotation=["buff"],
    notes=["Her heals are not modelled; as the main character she is scored by SPD."],
)
