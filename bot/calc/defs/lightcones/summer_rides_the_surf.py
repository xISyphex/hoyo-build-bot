# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/SummerRidesTheSurf.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [CRIT Rate, SPD% (Updraft), Elation (Uptrend), Elation Skill count]
DEFINITION = LightConeDef(
    id="23064",
    name="Summer Rides the Surf",
    effects=[
        Effect("spd%", LC(1), when=On("updraftSpdBuff"), as_teammate="main_only", source="Summer Rides the Surf"),
        Effect("elation", LC(2), when=On("uptrendElationBuff"), as_teammate="main_only", source="Summer Rides the Surf"),
    ],
    toggles=[Toggle("updraftSpdBuff", default=1, text="Updraft: SPD"),
             Toggle("uptrendElationBuff", default=1, text="Uptrend: Elation")],
    source="src/lib/conditionals/lightcone/5star/SummerRidesTheSurf.ts",
)
