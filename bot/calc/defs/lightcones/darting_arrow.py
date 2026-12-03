# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/DartingArrow.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [ATK% after a defeat, duration]
DEFINITION = LightConeDef(
    id="20007",
    name="Darting Arrow",
    effects=[Effect("atk%", LC(0), when=On("defeatedEnemyAtkBuff"), source="Darting Arrow")],
    toggles=[Toggle("defeatedEnemyAtkBuff", default=1, text="ATK after defeating an enemy")],
    source="src/lib/conditionals/lightcone/3star/DartingArrow.ts",
)
