# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/TheSeriousnessOfBreakfast.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, Enemies, LC, LightConeDef, Tog, Toggle

# Params: [DMG, ATK% per defeated enemy, max stacks]
DEFINITION = LightConeDef(
    id="21027",
    name="The Seriousness of Breakfast",
    effects=[Effect("atk%", LC(1) * Tog("defeatedEnemyAtkStacks"), source="The Seriousness of Breakfast")],
    toggles=[Toggle("defeatedEnemyAtkStacks", "slider", default=3, max=3, text="Enemies defeated")],
    source="src/lib/conditionals/lightcone/4star/TheSeriousnessOfBreakfast.ts",
)
