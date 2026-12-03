# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/Loop.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [DMG against Slowed enemies]
DEFINITION = LightConeDef(
    id="20011",
    name="Loop",
    effects=[Effect("dmg", LC(0), when=On("enemySlowedDmgBuff"), source="Loop")],
    toggles=[Toggle("enemySlowedDmgBuff", default=1, text="Enemy Slowed")],
    source="src/lib/conditionals/lightcone/3star/Loop.ts",
)
