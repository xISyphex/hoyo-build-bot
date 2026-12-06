# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/TheGreatCosmicEnterprise.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, Tog, Toggle

# Params: [ATK%, DMG per Weakness Type of the target]
DEFINITION = LightConeDef(
    id="22004",
    name="The Great Cosmic Enterprise",
    # 7 Weakness Types at most: a literal of the game text.
    effects=[Effect("dmg", LC(1) * Tog("weaknessTypes"), source="The Great Cosmic Enterprise")],
    toggles=[Toggle("weaknessTypes", "slider", default=7, max=7, text="Weakness Types of the target")],
    source="src/lib/conditionals/lightcone/4star/TheGreatCosmicEnterprise.ts",
)
