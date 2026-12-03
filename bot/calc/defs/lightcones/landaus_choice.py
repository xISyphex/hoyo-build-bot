# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/LandausChoice.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef

# Params: [aggro, DMG reduction]
DEFINITION = LightConeDef(
    id="21009",
    name="Landau's Choice",
    effects=[Effect("dmg_red", LC(1), source="Landau's Choice")],
    source="src/lib/conditionals/lightcone/4star/LandausChoice.ts",
)
