# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/UnderTheBlueSky.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [ATK%, CRIT Rate after a defeat, duration]
DEFINITION = LightConeDef(
    id="21019",
    name="Under the Blue Sky",
    effects=[Effect("cr", LC(1), when=On("defeatedEnemyCrBuff"), source="Under the Blue Sky")],
    toggles=[Toggle("defeatedEnemyCrBuff", default=1, text="CRIT Rate after defeating an enemy")],
    source="src/lib/conditionals/lightcone/4star/UnderTheBlueSky.ts",
)
