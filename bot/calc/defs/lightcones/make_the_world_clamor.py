# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/MakeTheWorldClamor.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [Ult DMG, energy]
DEFINITION = LightConeDef(
    id="21013",
    name="Make the World Clamor",
    effects=[Effect("dmg", LC(0), tags=Tag.ULT, when=On("ultDmgBuff"), source="Make the World Clamor")],
    toggles=[Toggle("ultDmgBuff", default=1, text="Ult DMG")],
    source="src/lib/conditionals/lightcone/4star/MakeTheWorldClamor.ts",
)
