# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/EyesOfThePrey.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, Tag

# Params: [EHR, DoT DMG]
DEFINITION = LightConeDef(
    id="21008",
    name="Eyes of the Prey",
    effects=[Effect("dmg", LC(1), tags=Tag.DOT, source="Eyes of the Prey")],
    source="src/lib/conditionals/lightcone/4star/EyesOfThePrey.ts",
)
