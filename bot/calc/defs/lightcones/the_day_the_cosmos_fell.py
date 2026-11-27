# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/TheDayTheCosmosFell.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [ATK%, CRIT DMG, duration]
DEFINITION = LightConeDef(
    id="21040",
    name="The Day The Cosmos Fell",
    effects=[Effect("cd", LC(1), when=On("cdBuffActive"), source="The Day The Cosmos Fell")],
    toggles=[Toggle("cdBuffActive", default=1, text="2 or more enemies with the Weakness hit")],
    source="src/lib/conditionals/lightcone/4star/TheDayTheCosmosFell.ts",
)
