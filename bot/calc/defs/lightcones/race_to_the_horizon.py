# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/RaceToTheHorizon.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, Tog, Toggle

# Params: [ATK%, CRIT DMG per FUA stack, duration, max stacks]
DEFINITION = LightConeDef(
    id="22008",
    name="Race to the Horizon",
    effects=[Effect("cd", LC(1) * Tog("fuaCdStacks"), source="Race to the Horizon")],
    toggles=[Toggle("fuaCdStacks", "slider", default=10, max=10, text="FUA stacks")],
    source="src/lib/conditionals/lightcone/4star/RaceToTheHorizon.ts",
)
