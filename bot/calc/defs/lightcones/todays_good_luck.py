# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/TodaysGoodLuck.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, Tog, Toggle

# Params: [CRIT Rate, Elation per stack, max stacks]
DEFINITION = LightConeDef(
    id="21065",
    name="Today's Good Luck",
    effects=[Effect("elation", LC(1) * Tog("elationStacks"), source="Today's Good Luck")],
    toggles=[Toggle("elationStacks", "slider", default=2, max=2, text="Elation stacks")],
    source="src/lib/conditionals/lightcone/4star/TodaysGoodLuck.ts",
)
