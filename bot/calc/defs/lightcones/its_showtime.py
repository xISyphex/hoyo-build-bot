# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/ItsShowtime.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, StatAtLeast, Tog, Toggle

# Params: [DMG per Trick stack, max stacks, duration, EHR threshold, ATK%]
# Fribbels adds LC(4) x base ATK as flat ATK, which is LC(4) as ATK%. The 80% EHR threshold is LC(3), the same at
# every superimposition (StatAtLeast takes a plain number).
DEFINITION = LightConeDef(
    id="21041",
    name="It's Showtime",
    effects=[
        Effect("dmg", LC(0) * Tog("trickStacks"), source="It's Showtime"),
        Effect("atk%", LC(4), when=StatAtLeast("ehr", 0.80), source="It's Showtime"),
    ],
    toggles=[Toggle("trickStacks", "slider", default=3, max=3, text="Trick stacks")],
    source="src/lib/conditionals/lightcone/4star/ItsShowtime.ts",
)
