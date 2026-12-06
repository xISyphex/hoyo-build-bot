# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/TextureOfMemories.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [Effect RES, Shield HP%, duration, cooldown, DMG reduction while shielded]
DEFINITION = LightConeDef(
    id="24002",
    name="Texture of Memories",
    effects=[Effect("dmg_red", LC(4), when=On("activeShieldDmgDecrease"), source="Texture of Memories")],
    toggles=[Toggle("activeShieldDmgDecrease", default=1, text="DMG reduction while shielded")],
    source="src/lib/conditionals/lightcone/5star/TextureOfMemories.ts",
)
