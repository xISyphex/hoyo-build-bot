# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/WoofWalkTime.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [ATK%, DMG against Burned or Bleeding enemies]
DEFINITION = LightConeDef(
    id="21026",
    name="Woof! Walk Time!",
    effects=[Effect("dmg", LC(1), when=On("enemyBurnedBleeding"), source="Woof! Walk Time!")],
    toggles=[Toggle("enemyBurnedBleeding", default=1, text="Enemy Burned or Bleeding")],
    source="src/lib/conditionals/lightcone/4star/WoofWalkTime.ts",
)
