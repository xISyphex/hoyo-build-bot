# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/ADreamScentedInWheat.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [CRIT Rate, Ult and FUA DMG]
DEFINITION = LightConeDef(
    id="21060",
    name="A Dream Scented in Wheat",
    effects=[Effect("dmg", LC(1), tags=Tag.ULT | Tag.FUA, when=On("ultFuaDmgBoost"), source="A Dream Scented in Wheat")],
    toggles=[Toggle("ultFuaDmgBoost", default=1, text="Ult and FUA DMG")],
    source="src/lib/conditionals/lightcone/4star/ADreamScentedInWheat.ts",
)
