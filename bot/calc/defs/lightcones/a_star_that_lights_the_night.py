# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/AStarThatLightsTheNight.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, Tag, Tog, TogAtLeast, Toggle

# Params: [-, energy, max Sail stacks, Assist DMG per Sail, stacks for the Ult bonus, Ult DMG per Sail, DEF ignore]
DEFINITION = LightConeDef(
    id="23060",
    name="A Star That Lights the Night",
    effects=[
        Effect("def_pen", LC(6), as_teammate="main_only", source="A Star That Lights the Night"),
        Effect("dmg", LC(3) * Tog("sailStacks"), tags=Tag.ASSIST, as_teammate="main_only", source="A Star That Lights the Night"),
        Effect("dmg", LC(5) * Tog("sailStacks"), tags=Tag.ULT, when=TogAtLeast("sailStacks", 3),
               as_teammate="main_only", source="A Star That Lights the Night"),
    ],
    toggles=[Toggle("sailStacks", "slider", default=3, max=3, text="Sail stacks")],
    source="src/lib/conditionals/lightcone/5star/AStarThatLightsTheNight.ts",
)
