# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/Swordplay.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, Tog, Toggle

# Params: [DMG per hit on the same target, max stacks]
DEFINITION = LightConeDef(
    id="21010",
    name="Swordplay",
    effects=[Effect("dmg", LC(0) * Tog("sameTargetHitStacks"), source="Swordplay")],
    toggles=[Toggle("sameTargetHitStacks", "slider", default=5, max=5, text="Hits on the same target")],
    source="src/lib/conditionals/lightcone/4star/Swordplay.ts",
)
