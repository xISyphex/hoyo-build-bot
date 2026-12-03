# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/ResolutionShinesAsPearlsOfSweat.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [Ensnare chance, DEF reduction (Ensnared), duration]
DEFINITION = LightConeDef(
    id="21015",
    name="Resolution Shines As Pearls of Sweat",
    effects=[Effect("def_pen", LC(1), target="team", when=On("targetEnsnared"), source="Resolution Shines As Pearls of Sweat")],
    toggles=[Toggle("targetEnsnared", default=1, teammate_default=1, text="Target Ensnared")],
    source="src/lib/conditionals/lightcone/4star/ResolutionShinesAsPearlsOfSweat.ts",
)
