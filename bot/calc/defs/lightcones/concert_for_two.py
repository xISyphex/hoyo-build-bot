# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/ConcertForTwo.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, Tog, Toggle

# Params: [DEF%, DMG per shielded character]
DEFINITION = LightConeDef(
    id="21043",
    name="Concert for Two",
    effects=[Effect("dmg", LC(1) * Tog("teammateShieldStacks"), source="Concert for Two")],
    toggles=[Toggle("teammateShieldStacks", "slider", default=4, max=4, text="Characters with a Shield")],
    source="src/lib/conditionals/lightcone/4star/ConcertForTwo.ts",
)
