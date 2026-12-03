# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/Reminiscence.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, Tog, Toggle

# Params: [DMG per stack for the wearer and memosprite, max stacks]
DEFINITION = LightConeDef(
    id="20022",
    name="Reminiscence",
    effects=[Effect("dmg", LC(0) * Tog("dmgStacks"), target="self+memo", source="Reminiscence")],
    toggles=[Toggle("dmgStacks", "slider", default=4, max=4, text="DMG stacks")],
    source="src/lib/conditionals/lightcone/3star/Reminiscence.ts",
)
