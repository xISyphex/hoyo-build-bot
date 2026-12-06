# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/ATrailOfBygoneBlood.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [CRIT Rate, Skill and Ult DMG]
DEFINITION = LightConeDef(
    id="21058",
    name="A Trail of Bygone Blood",
    effects=[Effect("dmg", LC(1), tags=Tag.SKILL | Tag.ULT, when=On("skillUltDmgBoost"), source="A Trail of Bygone Blood")],
    toggles=[Toggle("skillUltDmgBoost", default=1, text="Skill and Ult DMG")],
    source="src/lib/conditionals/lightcone/4star/ATrailOfBygoneBlood.ts",
)
