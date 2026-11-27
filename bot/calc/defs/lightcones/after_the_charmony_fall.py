# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/AfterTheCharmonyFall.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [Break Effect, SPD% after the Ultimate, duration]
DEFINITION = LightConeDef(
    id="21045",
    name="After the Charmony Fall",
    effects=[Effect("spd%", LC(1), when=On("spdBuff"), source="After the Charmony Fall")],
    toggles=[Toggle("spdBuff", default=1, text="SPD after the Ultimate")],
    source="src/lib/conditionals/lightcone/4star/AfterTheCharmonyFall.ts",
)
