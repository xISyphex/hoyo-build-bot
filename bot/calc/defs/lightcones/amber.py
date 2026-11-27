# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/Amber.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [DEF%, HP threshold, extra DEF% below it]
DEFINITION = LightConeDef(
    id="20003",
    name="Amber",
    effects=[Effect("def%", LC(2), when=On("hp50DefBuff"), source="Amber")],
    toggles=[Toggle("hp50DefBuff", default=1, text="HP below 50%")],
    source="src/lib/conditionals/lightcone/3star/Amber.ts",
)
