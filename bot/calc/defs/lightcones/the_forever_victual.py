# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/TheForeverVictual.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, Tog, Toggle

# Params: [ATK%, ATK% per Skill stack, max stacks]
DEFINITION = LightConeDef(
    id="22005",
    name="The Forever Victual",
    effects=[Effect("atk%", LC(1) * Tog("atkStacks"), source="The Forever Victual")],
    toggles=[Toggle("atkStacks", "slider", default=3, max=3, text="Skill stacks")],
    source="src/lib/conditionals/lightcone/4star/TheForeverVictual.ts",
)
