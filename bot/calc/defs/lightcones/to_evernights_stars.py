# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/ToEvernightsStars.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [HP%, memosprite DEF ignore (Noctis), DMG for the wearer and memosprite, energy]
DEFINITION = LightConeDef(
    id="23049",
    name="To Evernight's Stars",
    effects=[
        Effect("dmg", LC(2), target="self+memo", when=On("dmgBoost"), as_teammate="main_only", source="To Evernight's Stars"),
        # Fribbels targets the main character's memosprite, whoever wears the cone.
        Effect("def_pen", LC(1), target="memo", when=On("defPen"), as_teammate="main_only", source="To Evernight's Stars"),
        Effect("def_pen", LC(1), target="ally_memo", when=On("defPen"), as_teammate="teammate_only", source="To Evernight's Stars"),
    ],
    toggles=[Toggle("defPen", default=1, teammate_default=1, text="Noctis: memosprite DEF ignore"),
             Toggle("dmgBoost", default=1, text="DMG for the wearer and memosprite")],
    source="src/lib/conditionals/lightcone/5star/ToEvernightsStars.ts",
)
