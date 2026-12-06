# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/ShadowedByNight.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [Break Effect, SPD%, duration]
DEFINITION = LightConeDef(
    id="21047",
    name="Shadowed by Night",
    effects=[Effect("spd%", LC(1), when=On("spdBuff"), source="Shadowed by Night")],
    toggles=[Toggle("spdBuff", default=1, text="SPD after entering battle or Break DMG")],
    source="src/lib/conditionals/lightcone/4star/ShadowedByNight.ts",
)
