# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/CruisingInTheStellarSea.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [CRIT Rate, enemy HP threshold, extra CRIT Rate, ATK% after a defeat, duration]
DEFINITION = LightConeDef(
    id="24001",
    name="Cruising in the Stellar Sea",
    effects=[
        Effect("cr", LC(2), when=On("enemyHp50CrBoost"), source="Cruising in the Stellar Sea"),
        Effect("atk%", LC(3), when=On("enemyDefeatedAtkBuff"), source="Cruising in the Stellar Sea"),
    ],
    toggles=[Toggle("enemyHp50CrBoost", default=0, text="Enemy HP at 50% or less"),
             Toggle("enemyDefeatedAtkBuff", default=1, text="ATK after defeating an enemy")],
    source="src/lib/conditionals/lightcone/5star/CruisingInTheStellarSea.ts",
)
