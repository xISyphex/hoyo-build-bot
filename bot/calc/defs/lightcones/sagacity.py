# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/Sagacity.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [ATK% after the Ultimate, duration]
DEFINITION = LightConeDef(
    id="20020",
    name="Sagacity",
    effects=[Effect("atk%", LC(0), when=On("postUltAtkBuff"), source="Sagacity")],
    toggles=[Toggle("postUltAtkBuff", default=1, text="ATK after the Ultimate")],
    source="src/lib/conditionals/lightcone/3star/Sagacity.ts",
)
