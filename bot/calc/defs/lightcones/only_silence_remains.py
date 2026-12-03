# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/OnlySilenceRemains.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, EnemiesAtLeast, LC, LightConeDef, On, Toggle

# Params: [ATK%, CRIT Rate with 2 or fewer enemies]
DEFINITION = LightConeDef(
    id="21003",
    name="Only Silence Remains",
    effects=[Effect("cr", LC(1), when=On("enemies2CrBuff") & ~EnemiesAtLeast(3), source="Only Silence Remains")],
    toggles=[Toggle("enemies2CrBuff", default=1, text="CRIT Rate with 2 or fewer enemies")],
    source="src/lib/conditionals/lightcone/4star/OnlySilenceRemains.ts",
)
