# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/FinalVictor.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, Tog, Toggle

# Params: [ATK%, CRIT DMG per Good Fortune stack, max stacks]
DEFINITION = LightConeDef(
    id="21037",
    name="Final Victor",
    effects=[Effect("cd", LC(1) * Tog("goodFortuneStacks"), source="Final Victor")],
    toggles=[Toggle("goodFortuneStacks", "slider", default=4, max=4, text="Good Fortune stacks")],
    source="src/lib/conditionals/lightcone/4star/FinalVictor.ts",
)
