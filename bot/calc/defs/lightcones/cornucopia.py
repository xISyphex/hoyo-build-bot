# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/Cornucopia.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [Outgoing Healing of the Skill and Ultimate]
DEFINITION = LightConeDef(
    id="20001",
    name="Cornucopia",
    effects=[Effect("ohb", LC(0), tags=Tag.SKILL | Tag.ULT, when=On("healingBuff"), source="Cornucopia")],
    toggles=[Toggle("healingBuff", default=1, text="Outgoing Healing of the Skill and Ultimate")],
    source="src/lib/conditionals/lightcone/3star/Cornucopia.ts",
)
