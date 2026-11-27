# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/Fermata.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [Break Effect, DMG against Shocked or Wind Sheared enemies]
DEFINITION = LightConeDef(
    id="21022",
    name="Fermata",
    effects=[Effect("dmg", LC(1), when=On("enemyShockWindShear"), source="Fermata")],
    toggles=[Toggle("enemyShockWindShear", default=1, text="Enemy Shocked or Wind Sheared")],
    source="src/lib/conditionals/lightcone/4star/Fermata.ts",
)
