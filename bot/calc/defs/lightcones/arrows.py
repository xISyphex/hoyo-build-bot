# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/Arrows.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [CRIT Rate at battle start, duration]
DEFINITION = LightConeDef(
    id="20000",
    name="Arrows",
    effects=[Effect("cr", LC(0), when=On("critBuff"), source="Arrows")],
    toggles=[Toggle("critBuff", default=1, text="CRIT Rate at battle start")],
    source="src/lib/conditionals/lightcone/3star/Arrows.ts",
)
