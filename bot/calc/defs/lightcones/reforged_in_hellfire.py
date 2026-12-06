# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/ReforgedInHellfire.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [HP%, energy, duration, CRIT DMG taken (Purgatory), extra CRIT DMG taken from the wearer]
DEFINITION = LightConeDef(
    id="23059",
    name="Reforged in Hellfire",
    effects=[
        Effect("cd_boost", LC(4), when=On("purgatoryState"), as_teammate="main_only", source="Reforged in Hellfire"),
        Effect("cd_boost", LC(3), target="team", when=On("purgatoryState"), source="Reforged in Hellfire"),
    ],
    toggles=[Toggle("purgatoryState", default=1, teammate_default=1, text="Purgatory on the target")],
    source="src/lib/conditionals/lightcone/5star/ReforgedInHellfire.ts",
)
