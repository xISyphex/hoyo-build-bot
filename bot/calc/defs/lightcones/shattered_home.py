# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/ShatteredHome.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [enemy HP threshold, DMG]
DEFINITION = LightConeDef(
    id="20009",
    name="Shattered Home",
    effects=[Effect("dmg", LC(1), when=On("enemyHp50Buff"), source="Shattered Home")],
    toggles=[Toggle("enemyHp50Buff", default=1, text="Enemy HP above 50%")],
    source="src/lib/conditionals/lightcone/3star/ShatteredHome.ts",
)
