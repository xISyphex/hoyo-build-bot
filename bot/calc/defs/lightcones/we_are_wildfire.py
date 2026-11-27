# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/WeAreWildfire.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [heal, team DMG reduction, duration]
DEFINITION = LightConeDef(
    id="21023",
    name="We Are Wildfire",
    effects=[Effect("dmg_red", LC(1), target="team", when=On("initialDmgReductionBuff"), source="We Are Wildfire")],
    toggles=[Toggle("initialDmgReductionBuff", default=0, teammate_default=0, text="Team DMG reduction at battle start")],
    source="src/lib/conditionals/lightcone/4star/WeAreWildfire.ts",
)
