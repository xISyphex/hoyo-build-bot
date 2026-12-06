# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/ThoughWorldsApart.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, MainHasMemo, On, Toggle

# Params: [ATK%, Redoubt DMG, extra DMG with summons, duration, heals]
DEFINITION = LightConeDef(
    id="23051",
    name="Though Worlds Apart",
    effects=[
        Effect("dmg", LC(1), target="team", when=On("dmgBoost"), source="Though Worlds Apart"),
        # Fribbels: action.config.hasSummons, the main character's.
        Effect("dmg", LC(2), target="team", when=On("dmgBoost") & MainHasMemo(), source="Though Worlds Apart"),
    ],
    toggles=[Toggle("dmgBoost", default=1, teammate_default=1, text="Redoubt")],
    source="src/lib/conditionals/lightcone/5star/ThoughWorldsApart.ts",
)
