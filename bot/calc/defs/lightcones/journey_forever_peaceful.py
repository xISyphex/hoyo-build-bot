# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/JourneyForeverPeaceful.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [Shield Effect, DMG of shielded allies]
DEFINITION = LightConeDef(
    id="21053",
    name="Journey, Forever Peaceful",
    effects=[Effect("dmg", LC(1), target="team", when=On("dmgBoost"), source="Journey, Forever Peaceful")],
    toggles=[Toggle("dmgBoost", default=1, teammate_default=1, text="DMG of shielded allies")],
    source="src/lib/conditionals/lightcone/4star/JourneyForeverPeaceful.ts",
    notes=["The Shield Effect bonus is not counted: shields are not scored."],
)
