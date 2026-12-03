# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/GeniusesRepose.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [ATK%, CRIT DMG after a defeat, duration]
DEFINITION = LightConeDef(
    id="21020",
    name="Geniuses' Repose",
    effects=[Effect("cd", LC(1), when=On("defeatedEnemyCdBuff"), source="Geniuses' Repose")],
    toggles=[Toggle("defeatedEnemyCdBuff", default=1, text="CRIT DMG after defeating an enemy")],
    source="src/lib/conditionals/lightcone/4star/GeniusesRepose.ts",
)
