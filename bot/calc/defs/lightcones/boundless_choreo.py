# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/BoundlessChoreo.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [CRIT Rate, CRIT DMG against Slowed or DEF-reduced enemies]
DEFINITION = LightConeDef(
    id="21044",
    name="Boundless Choreo",
    effects=[Effect("cd", LC(1), when=On("enemyDefReducedSlowed"), source="Boundless Choreo")],
    toggles=[Toggle("enemyDefReducedSlowed", default=1, text="Enemy Slowed or DEF-reduced")],
    source="src/lib/conditionals/lightcone/4star/BoundlessChoreo.ts",
)
