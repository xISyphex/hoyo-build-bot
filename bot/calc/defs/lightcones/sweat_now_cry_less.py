# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/SweatNowCryLess.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [CRIT Rate, DMG of the wearer and memosprite]
DEFINITION = LightConeDef(
    id="21052",
    name="Sweat Now, Cry Less",
    effects=[Effect("dmg", LC(1), target="self+memo", when=On("dmgBoost"), source="Sweat Now, Cry Less")],
    toggles=[Toggle("dmgBoost", default=1, text="Memosprite on the field")],
    source="src/lib/conditionals/lightcone/4star/SweatNowCryLess.ts",
)
