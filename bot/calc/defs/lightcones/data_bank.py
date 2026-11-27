# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/DataBank.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [Ult DMG]
DEFINITION = LightConeDef(
    id="20006",
    name="Data Bank",
    effects=[Effect("dmg", LC(0), tags=Tag.ULT, when=On("ultDmgBuff"), source="Data Bank")],
    toggles=[Toggle("ultDmgBuff", default=1, text="Ult DMG")],
    source="src/lib/conditionals/lightcone/3star/DataBank.ts",
)
