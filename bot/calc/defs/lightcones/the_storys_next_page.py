# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/TheStorysNextPage.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [HP%, Outgoing Healing of the wearer and memosprite, duration]
DEFINITION = LightConeDef(
    id="21054",
    name="The Story's Next Page",
    effects=[Effect("ohb", LC(1), target="self+memo", when=On("ohbBuff"), source="The Story's Next Page")],
    toggles=[Toggle("ohbBuff", default=1, text="Outgoing Healing after the memosprite attacks")],
    source="src/lib/conditionals/lightcone/4star/TheStorysNextPage.ts",
)
