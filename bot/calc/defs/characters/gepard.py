# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1100/Gepard.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Gepard. Fribbels scores him by his Ultimate Shield (DEF x scaling + flat); Shield bonuses are not modelled."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, On, P, Scale, T, Tag, Toggle, Trace

DEFINITION = CharacterDef(
    id="1104",
    name="Gepard",
    source="src/lib/conditionals/character/1100/Gepard.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20)]),
        "shield": Ability("shield", [Hit("buff", Tag.NONE, src="def", ratio=P("ult", 0), flat=P("ult", 2),
                                         label="Ultimate Shield")], turn=False),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        # A6 "Grit": ATK + 35% of DEF
        Effect("atk", Scale("def", T(3, 0)), when=Trace(3), as_teammate="main_only", source="Trace A6"),
        Effect("res", 0.20, target="team", when=Eidolon(4) & On("e4TeamResBuff"), source="E4"),
    ],
    toggles=[Toggle("e4TeamResBuff", default=1, text="E4: team Effect RES")],
    rotation=["shield"],
    notes=["As the main character he is scored by his Ultimate Shield (Fribbels' combo)."],
)
